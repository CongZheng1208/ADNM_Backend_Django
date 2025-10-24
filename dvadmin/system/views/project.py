import os
import threading
import time
import logging
import sys
import base64
import datetime
from django.http import FileResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from collections import defaultdict
from dvadmin.system.models import (Project, ProjectRolePermission, 
                                   ProjectUserPermission, Role, 
                                   )
from dvadmin.utils.serializers import CustomModelSerializer
from dvadmin.utils.viewset import CustomModelViewSet
from django.db import transaction
from dvadmin.utils.json_response import DetailResponse, ErrorResponse, SuccessResponse
import uuid
from django.db.models import ForeignKey
from django.db import transaction

import uuid
import threading
from django.db import transaction
from django.utils import timezone

# 全局变量存储克隆任务进度
clone_tasks = {}
clone_lock = threading.Lock()

# 获取项目根目录并添加到系统路径
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(BASE_DIR)



from django.conf import settings

# 设置日志
logger = logging.getLogger(__name__)

# 用于存储任务状态
task_status = defaultdict(dict)
task_lock = threading.Lock()

class ProjectSerializer(CustomModelSerializer):
    class Meta:
        model = Project
        fields = "__all__"

# 新增：角色-项目权限序列化器
class RoleProjectPermissionSerializer(CustomModelSerializer):
    """用于返回角色关联的项目及权限信息"""
    project_detail = ProjectSerializer(source='project', read_only=True)  # 嵌套项目详情
    
    class Meta:
        model = ProjectRolePermission
        fields = ['id', 'project', 'project_detail', 'permission', 'permission']
        
    def get_permission_display(self, obj):
        """返回权限的中文显示值"""
        return obj.get_permission_display()
    

class ProjectViewSet(CustomModelViewSet):
    queryset = Project.objects.all()
    serializer_class = ProjectSerializer

    def create(self, request, *args, **kwargs):
        """
        Override create method:
        1. 创建项目
        2. 关联角色权限
        3. 启动异步任务复制project_id=1的参数
        4. 将owner字段从角色ID数组改为角色名称数组
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        role_id_list = request.data.get('role', [])
        if not isinstance(role_id_list, list):
            role_id_list = [role_id_list]

        # 确保role_id_list为字符串列表（方便处理）
        role_id_list = [str(rid) for rid in role_id_list]
        if not role_id_list:
            return ErrorResponse(msg='Missing role_id parameter (at least one role ID is required)', code=400)
        
        try:
            with transaction.atomic():
                # 1. 验证角色ID并转换为整数
                try:
                    role_id_nums = [int(rid) for rid in role_id_list]
                except ValueError as e:
                    invalid_ids = [rid for rid in role_id_list if not rid.isdigit()]
                    raise Exception(f"Role IDs must be numbers. Invalid IDs: {','.join(invalid_ids)}")
                
                # 2. 查询有效的角色（并添加默认角色ID=1）
                role_id_nums.append(1)  # 保留原有逻辑：添加默认角色
                valid_roles = Role.objects.filter(id__in=role_id_nums)
                valid_role_ids = [role.id for role in valid_roles]
                
                # 检查无效角色ID
                invalid_role_ids = [str(rid) for rid in role_id_nums if rid not in valid_role_ids]
                if invalid_role_ids:
                    raise Exception(f"The following role IDs do not exist: {','.join(invalid_role_ids)}")
                
                # 3. 生成角色名称数组（核心修改：将ID转换为名称）
                owner_names = [role.name for role in valid_roles]  # 提取角色名称
                
                # 4. 准备要保存到owner字段的数据（角色名称数组）
                validated_data = serializer.validated_data
                validated_data['owner'] = owner_names  # 存储名称数组，而非ID数组
                
                # 5. 创建项目实例
                project_instance = serializer.save(**validated_data)
                
                # 6. 关联选中的角色为admin权限（原有逻辑不变）
                for role in valid_roles:
                    ProjectRolePermission.objects.create(
                        project=project_instance,
                        role=role,
                        permission="admin"
                    )
                
                # 7. 关联其他角色为read-only权限（原有逻辑不变）
                all_roles = Role.objects.all()
                other_roles = all_roles.exclude(id__in=valid_role_ids)
                for role in other_roles:
                    ProjectRolePermission.objects.create(
                        project=project_instance,
                        role=role,
                        permission="read-only"
                    )
                
                # 8. 启动异步任务复制参数（原有逻辑不变）
                task_id = str(uuid.uuid4())
                source_project_id = 1
                with clone_lock:
                    clone_tasks[task_id] = {
                        'status': 'pending',
                        'progress': 0,
                        'message': 'Prepare to start copying parameters'
                    }
                threading.Thread(
                    target=self.copy_parameters_task,
                    args=(source_project_id, project_instance.id, task_id),
                    daemon=True
                ).start()
                
                # 9. 构建返回数据（owner_roles改为名称数组）
                return SuccessResponse(
                    data={
                        "project": serializer.data,
                        "owner_roles": owner_names,  # 返回角色名称数组
                        "admin_roles": [{"id": str(role.id), "name": role.name} for role in valid_roles],
                        "read_only_roles": [{"id": str(role.id), "name": role.name} for role in other_roles],
                        "clone_task_id": task_id
                    },
                    msg="Project created successfully. The bus record parameter copy has been initiated"
                )
        
        except Exception as e:
            logger.error(f"Failed to create project: {str(e)}", exc_info=True)
            return ErrorResponse(msg=f"Creation failed: {str(e)}", code=400)
    
  
    def get_queryset(self):
        """
        根据请求中的project_id过滤 queryset
        """
        queryset = Project.objects.all()
        user_id = self.request.query_params.get('user_id')  
        
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        
        return queryset
