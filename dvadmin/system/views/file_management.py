from logging import getLogger
from rest_framework.views import APIView
from rest_framework import status
from django.conf import settings
import os
import zipfile
from io import BytesIO
from django.http import HttpResponse
from dvadmin.utils.json_response import SuccessResponse
import tempfile
from dvadmin.system.models import Users
logger = getLogger(__name__)


class XMLSaveView(APIView):
    def post(self, request):
        path = request.data.get('path')  # 相对路径，如"user1/file.xml"
        content = request.data.get('content')  # XML内容
        
        # 拼接完整路径（保存到CPL Config目录）
        full_path = os.path.join(settings.CPL_CONFIG_DIR, path)
        # 确保父目录存在
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        
        try:
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)
            # 成功响应：返回状态和提示
            return SuccessResponse(data={"status": "success"}, msg="XML文件保存成功")
        except Exception as e:
            # 错误响应：传递500状态码和错误信息
            return SuccessResponse(
                data={"error": f"保存失败：{str(e)}"},
                msg="XML文件保存失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class XMLReadView(APIView):
    def get(self, request):
        path = request.query_params.get('path')  # 文件相对路径
        dir_type = request.query_params.get('dir_type')  # 区分目录：cpl_config/icd_version
        
        # 选择目录
        base_dir = settings.CPL_CONFIG_DIR if dir_type == 'cpl_config' else settings.ICD_VERSION_DIR
        full_path = os.path.join(base_dir, path)
        
        if not os.path.exists(full_path):
            # 文件不存在：返回404错误
            return SuccessResponse(
                data={"error": "文件不存在"},
                msg="XML文件不存在",
                code=status.HTTP_404_NOT_FOUND
            )
        
        try:
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()
            # 成功响应：返回XML内容，指定content_type
            return SuccessResponse(
                data=content,
                msg="XML文件读取成功",
                content_type='application/xml'
            )
        except Exception as e:
            # 读取失败：返回500错误
            return SuccessResponse(
                data={"error": f"读取失败：{str(e)}"},
                msg="XML文件读取失败",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


import os
import time
import logging
from functools import lru_cache
from django.conf import settings
from rest_framework.views import APIView
from rest_framework import status


logger = logging.getLogger(__name__)

# 缓存装饰器 - 缓存目录树结果，有效期5分钟
def cache_directory_tree(ttl=300):
    def decorator(func):
        cache = {}
        
        def wrapper(*args, **kwargs):
            # 创建唯一缓存键
            key = (args, frozenset(kwargs.items()))
            now = time.time()
            
            # 检查缓存是否有效
            if key in cache:
                cached_time, cached_result = cache[key]
                if now - cached_time < ttl:
                    return cached_result
            
            # 计算结果并缓存
            result = func(*args, **kwargs)
            cache[key] = (now, result)
            return result
        
        return wrapper
    return decorator

class DirectoryTreeView(APIView):
    # 使用os.scandir替代os.listdir，减少系统调用
    @cache_directory_tree(ttl=300)  # 缓存结果5分钟
    def get_directory_tree(self, dir_path):
        tree = []
        # 使用scandir一次获取文件属性，减少系统调用
        with os.scandir(dir_path) as entries:
            for entry in entries:
                # 过滤系统隐藏文件
                if entry.name.startswith('.'):
                    continue
                    
                if entry.name in ('.', '..'):
                    continue
                    
                if entry.is_dir(follow_symlinks=False):
                    # 递归处理子目录
                    children = self.get_directory_tree(entry.path)
                    # 只添加包含有效子节点的目录
                    if children:
                        tree.append({
                            'label': entry.name,
                            'children': children
                        })
                else:
                    # 只保留XML文件
                    if entry.name.endswith('.xml'):
                        tree.append({
                            'label': entry.name,
                            'children': []
                        })
        return tree

    @cache_directory_tree(ttl=300)  # 缓存结果5分钟
    def get_filtered_directory_tree_with_instance(self, dir_path, current_level=1, user_role=None, is_manager=False, is_instance=True):
        tree = []
        with os.scandir(dir_path) as entries:
            for entry in entries:
                # 过滤系统隐藏文件
                if entry.name.startswith('.'):
                    continue
                    
                if entry.name in ('.', '..'):
                    continue

                # 1. 层级过滤逻辑 - 尽早剪枝
                if current_level == 1 and not is_manager:
                    if entry.name != user_role:
                        continue
                if current_level == 2:
                    if entry.name not in ('Hosted Applications', 'Hosted Functions'):
                        continue

                # 2. Instance相关过滤逻辑
                if current_level == 3:
                    if entry.is_dir(follow_symlinks=False):
                        if entry.name == 'Instances' and not is_instance:
                            continue
                        if entry.name != 'Instances' and is_instance:
                            continue

                # 3. 递归处理子目录/文件
                if entry.is_dir(follow_symlinks=False):
                    
                    # 预检查目录是否可能包含有效文件，减少无效递归
                    if self._has_potential_files(entry.path, current_level + 1, is_instance):
                        child_tree = self.get_filtered_directory_tree_with_instance(
                            dir_path=entry.path,
                            current_level=current_level + 1,
                            user_role=user_role,
                            is_manager=is_manager,
                            is_instance=is_instance
                        )
                        if child_tree:
                            tree.append({
                                'label': entry.name,
                                'children': child_tree
                            })
                else:
                    # 只保留XML文件
                    if is_instance and entry.name.endswith('.xml'):
                        tree.append({
                            'label': entry.name,
                            'children': []
                        })

        return tree
    
    def _has_potential_files(self, dir_path, level, is_instance):
        """快速检查目录是否可能包含有效文件，避免无效递归"""
        try:
            with os.scandir(dir_path) as entries:
                for entry in entries:
                    if entry.name.startswith('.'):
                        continue
                        
                    if entry.is_dir(follow_symlinks=False):
                        return True  # 有子目录就可能有有效文件
                    else:
                        # 检查是否是需要的XML文件
                        if is_instance and entry.name.endswith('.xml'):
                            return True
            return False
        except:
            return False

    def get(self, request):
        # 1. 获取请求参数
        username = request.query_params.get('username')
        dir_type = request.query_params.get('dir_type', 'icd_version')
        is_instance_str = request.query_params.get('isInstance')
        is_instance = None
        if is_instance_str is not None:
            is_instance = is_instance_str.lower() in ('true', '1')

        # 2. 用户验证逻辑
        try:
            user = Users.objects.get(username=username)
        except Users.DoesNotExist:
            return SuccessResponse(
                data={"error": "用户不存在"},
                msg="获取目录树失败：用户不存在",
                code=status.HTTP_404_NOT_FOUND
            )

        # 3. 基础目录选择
        if dir_type == 'cpl_config':
            base_dir = settings.CPL_CONFIG_DIR
        else:
            base_dir = settings.ICD_VERSION_DIR
            
        if not os.path.isdir(base_dir):
            logger.error(f"基础目录不存在：{base_dir}")
            return SuccessResponse(
                data={"error": "基础目录不存在"},
                msg="获取目录树失败：基础目录不存在",
                code=status.HTTP_404_NOT_FOUND
            )

        # 4. 目录树生成逻辑
        start_time = time.time()
        is_manager = (user.username == 'manager')
        # user_role = getattr(user, 'username', '')
        user_role = user.username 

        try:
            if is_instance is not None:
                logger.info(f"用户 {username} 启用 Instance 过滤，isInstance={is_instance}")
                if is_manager:
                    tree = self.get_filtered_directory_tree_with_instance(
                        dir_path=base_dir,
                        current_level=1,
                        is_manager=True,
                        is_instance=is_instance
                    )
                else:
                    user_role_dir = os.path.join(base_dir, user_role)
                    if not os.path.isdir(user_role_dir):
                        return SuccessResponse(
                            data={"error": "用户角色目录不存在"},
                            msg="获取目录树失败：用户角色目录不存在",
                            code=status.HTTP_404_NOT_FOUND
                        )
                    role_tree = self.get_filtered_directory_tree_with_instance(
                        dir_path=user_role_dir,
                        current_level=2,
                        user_role=user_role,
                        is_manager=False,
                        is_instance=is_instance
                    )

                    
                    tree = [{
                        'label': user_role,
                        'children': role_tree
                    }]
            else:
                logger.info(f"用户 {username} 未启用 Instance 过滤，使用原有逻辑")
                if user.username == 'manager':
                    tree = self.get_directory_tree(base_dir)
                else:
                    user_dir = os.path.join(base_dir, user.username)
                    if not os.path.isdir(user_dir):
                        return SuccessResponse(
                            data={"error": "用户目录不存在"},
                            msg="获取目录树失败：用户目录不存在",
                            code=status.HTTP_404_NOT_FOUND
                        )
                    tree = [{
                        'label': user.username,
                        'children': self.get_directory_tree(user_dir)
                    }]

            logger.info(f"目录树生成完成，耗时: {time.time() - start_time:.2f}秒")
            return SuccessResponse(data=tree, msg="获取目录树成功")

        except Exception as e:
            logger.error(f"生成目录树失败：{str(e)}", exc_info=True)
            return SuccessResponse(
                data={"error": f"获取目录树失败：{str(e)}"},
                msg="获取目录树失败：服务器内部错误",
                code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    




class ZipDownloadView(APIView):
    def get(self, request):
        username = request.query_params.get('username')
        if not username:
            # 缺少参数：返回400错误
            return SuccessResponse(
                data={"error": "缺少username参数"},
                msg="ZIP打包失败：缺少用户名参数",
                code=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = Users.objects.get(username=username)
        except Users.DoesNotExist:
            # 用户不存在：返回404错误
            return SuccessResponse(
                data={"error": f"用户 {username} 不存在"},
                msg="ZIP打包失败：用户不存在",
                code=status.HTTP_404_NOT_FOUND
            )

        # 确定打包目录
        if user.username == 'manager':
            target_dir = settings.CPL_CONFIG_DIR
            if not os.path.isdir(target_dir):
                # 管理员目录不存在：返回404错误
                return SuccessResponse(
                    data={"error": "管理员目录不存在"},
                    msg="ZIP打包失败：管理员目录不存在",
                    code=status.HTTP_404_NOT_FOUND
                )
        else:
            target_dir = os.path.join(settings.CPL_CONFIG_DIR, user.username)
            if not os.path.isdir(target_dir):
                # 用户目录不存在：返回404错误
                return SuccessResponse(
                    data={"error": "用户目录不存在"},
                    msg="ZIP打包失败：用户目录不存在",
                    code=status.HTTP_404_NOT_FOUND
                )

        # 使用临时文件存储ZIP
        with tempfile.NamedTemporaryFile(mode='w+b', suffix='.zip', delete=False) as temp_zip_file:
            file_count = 0

            # 写入ZIP到临时文件
            with zipfile.ZipFile(temp_zip_file, 'w', zipfile.ZIP_DEFLATED, allowZip64=True) as zip_file:
                for root, dirs, files in os.walk(target_dir):
                    dirs[:] = [d for d in dirs if not d.startswith('.')]
                    for file in files:
                        if file.endswith('.xml') and not file.startswith('.'):
                            file_path = os.path.join(root, file)
                            arcname = os.path.relpath(file_path, settings.CPL_CONFIG_DIR).replace(os.sep, '/')
                            with open(file_path, 'rb') as f:
                                zip_file.writestr(arcname, f.read())
                            file_count += 1

            # 检查空ZIP
            if file_count == 0:
                os.unlink(temp_zip_file.name)
                # 无XML文件：返回400错误
                return SuccessResponse(
                    data={"error": "目录下无XML文件"},
                    msg="ZIP打包失败：目录下无有效XML文件",
                    code=status.HTTP_400_BAD_REQUEST
                )

            # 重置临时文件指针到开头
            temp_zip_file.seek(0)
            # 读取ZIP文件内容为二进制数据
            zip_content = temp_zip_file.read()
            # 获取文件大小
            file_size = os.path.getsize(temp_zip_file.name)
            # 获取文件名
            filename = f"{user.username}_Config.zip"

        # 删除临时文件
        os.unlink(temp_zip_file.name)

        # 编码ZIP内容并返回成功响应
        import base64
        zip_base64 = base64.b64encode(zip_content).decode('utf-8')
        
        return SuccessResponse({
            "file_data": zip_base64,
            "file_name": filename,
            "file_size": file_size
        }, msg="ZIP文件打包成功")