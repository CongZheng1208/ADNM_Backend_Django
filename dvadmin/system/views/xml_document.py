import logging
from rest_framework import serializers, viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.conf import settings
import os
import zipfile
from io import BytesIO

# 导入关联模型和序列化器
from dvadmin.system.models import XmlDocument, XmlElement
# 若需使用XmlElement的列表序列化器，确保导入路径正确
# from dvadmin.system.views.xml_element import XmlElementListSerializer
logger = logging.getLogger(__name__)

class XmlDocumentListSerializer(serializers.ModelSerializer):
    """XML文档列表序列化器：列表查询时使用，返回核心字段"""
    full_path = serializers.CharField(read_only=True, source='full_path')  # 自定义属性（需在XmlDocument模型中定义）
    file_exists = serializers.SerializerMethodField()  # 新增：判断文件是否实际存在于服务器

    class Meta:
        model = XmlDocument
        fields = [
            "DocumentId", "FileName", "FilePath", "full_path",
            "Level1", "Level2", "file_exists"
        ]

    def get_file_exists(self, obj):
        """判断服务器上是否存在该XML文件"""
        # 拼接服务器实际文件路径（需与PHP脚本的存储路径一致，如../CPL Config/或../ICD Version 6.3/）
        base_dir = getattr(settings, 'CPL_CONFIG_DIR', os.path.join(settings.BASE_DIR, 'CPL Config'))
        full_file_path = os.path.join(base_dir, obj.FilePath, obj.FileName)
        return os.path.exists(full_file_path)


class XmlDocumentDetailSerializer(serializers.ModelSerializer):
    """XML文档详情序列化器：详情查询/创建/更新时使用，返回所有字段"""
    full_path = serializers.CharField(read_only=True, source='full_path')
    file_content = serializers.CharField(write_only=True, required=False)  # 新增：写入XML文件内容（仅用于创建/更新）

    class Meta:
        model = XmlDocument
        fields = "__all__"
        read_only_fields = ["DocumentId"]  # 主键字段只读

    def validate(self, data):
        """数据验证：确保文件路径和文件名不为空，且路径格式合法"""
        if not data.get("FilePath") or not data.get("FileName"):
            raise serializers.ValidationError({"error": "文件路径（FilePath）和文件名（FileName）不能为空"})
        # 禁止路径遍历（如../跳出基础目录）
        base_dir = getattr(settings, 'CPL_CONFIG_DIR', os.path.join(settings.BASE_DIR, 'CPL Config'))
        full_file_path = os.path.abspath(os.path.join(base_dir, data["FilePath"], data["FileName"]))
        if not full_file_path.startswith(os.path.abspath(base_dir)):
            raise serializers.ValidationError({"error": "非法文件路径，禁止跨目录访问"})
        return data

    def create(self, validated_data):
        """重写创建逻辑：若传入file_content，自动创建XML文件到服务器"""
        file_content = validated_data.pop("file_content", None)  # 提取文件内容（可选）
        document = super().create(validated_data)  # 先创建数据库记录

        # 若有文件内容，写入服务器
        if file_content:
            base_dir = getattr(settings, 'CPL_CONFIG_DIR', os.path.join(settings.BASE_DIR, 'CPL Config'))
            full_file_path = os.path.join(base_dir, document.FilePath, document.FileName)
            # 确保父目录存在
            os.makedirs(os.path.dirname(full_file_path), exist_ok=True)
            with open(full_file_path, 'w', encoding='utf-8') as f:
                f.write(file_content)
        return document

    def update(self, instance, validated_data):
        """重写更新逻辑：支持更新XML文件内容"""
        file_content = validated_data.pop("file_content", None)
        document = super().update(instance, validated_data)  # 先更新数据库记录

        # 若有文件内容，更新服务器文件
        if file_content:
            base_dir = getattr(settings, 'CPL_CONFIG_DIR', os.path.join(settings.BASE_DIR, 'CPL Config'))
            full_file_path = os.path.join(base_dir, document.FilePath, document.FileName)
            with open(full_file_path, 'w', encoding='utf-8') as f:
                f.write(file_content)
        return document


class XmlDocumentViewSet(viewsets.ModelViewSet):
    """
    XML文档接口集：在原有CRUD基础上，整合PHP脚本核心功能
    新增PHP相关功能接口：
    1. /api/xmldocuments/file/read/：读取服务器上的XML文件内容（对应PHP的XML读取脚本）
    2. /api/xmldocuments/directory-tree/：生成XML存储目录的层级树（对应PHP的目录树脚本）
    3. /api/xmldocuments/zip-download/：按角色批量下载XML文件（对应PHP的ZIP下载脚本）
    4. /api/xmldocuments/{id}/elements/：获取指定文档关联的XML元素（原有注释接口完善）
    """
    queryset = XmlDocument.objects.all()
    # permission_classes = [IsAuthenticated]  # 仅登录用户可访问
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["Level1", "Level2", "Level3", "Level4"]  # 按层级过滤
    search_fields = ["FileName", "FilePath", "Level1", "Level2"]  # 模糊搜索
    ordering_fields = ["DocumentId", "FileName", "Level1", "Level2"]
    ordering = ["DocumentId"]

    def get_serializer_class(self):
        """动态选择序列化器"""
        if self.action == "list":
            return XmlDocumentListSerializer
        return XmlDocumentDetailSerializer

    def get_base_dir(self):
        """获取XML文件存储基础目录（与PHP脚本保持一致）"""
        # 在settings.py中配置：CPL_CONFIG_DIR = os.path.join(BASE_DIR, 'CPL Config')
        return getattr(settings, 'CPL_CONFIG_DIR', os.path.join(settings.BASE_DIR, 'CPL Config'))
    


    
    @action(detail=False, methods=["get"])
    def multi_search(self, request):
        """
        多关键词联合查询：支持文件名、路径、层级分类的组合模糊查询
        请求参数：
            - file_name: 文件名模糊匹配（可选）
            - file_path: 文件路径模糊匹配（可选）
            - level1: 一级分类模糊匹配（可选）
            - level2: 二级分类模糊匹配（可选）
            - level3: 三级分类模糊匹配（可选）
            - level4: 四级分类模糊匹配（可选）
            - page: 页码（默认1）
            - page_size: 每页条数（默认10）
        返回：分页后的文档列表（含文件存在状态、完整路径）
        """
        # 1. 获取请求参数
        file_name = request.query_params.get("file_name", "")
        file_path = request.query_params.get("file_path", "")
        level1 = request.query_params.get("level1", "")
        level2 = request.query_params.get("level2", "")
        level3 = request.query_params.get("level3", "")
        level4 = request.query_params.get("level4", "")

        # 2. 构建查询条件（多条件联合模糊查询）
        queryset = self.get_queryset()
        if file_name:
            queryset = queryset.filter(FileName__icontains=file_name)
        if file_path:
            queryset = queryset.filter(FilePath__icontains=file_path)
        if level1:
            queryset = queryset.filter(Level1__icontains=level1)
        if level2:
            queryset = queryset.filter(Level2__icontains=level2)
        if level3:
            queryset = queryset.filter(Level3__icontains=level3)
        if level4:
            queryset = queryset.filter(Level4__icontains=level4)

        # 3. 分页处理
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = XmlDocumentListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        # 4. 无分页时返回完整列表
        serializer = XmlDocumentListSerializer(queryset, many=True)
        return Response(serializer.data)


    @action(detail=False, methods=["get"])
    def file_read(self, request):
        """
        读取服务器上的XML文件内容（对应PHP的XML读取脚本）
        请求参数：?file_path=子目录&file_name=xxx.xml（如?file_path=user1&file_name=config.xml）
        返回：XML格式内容（Content-Type: application/xml）
        """
        file_path = request.query_params.get("file_path", "")  # 相对路径（如user1/subdir）
        file_name = request.query_params.get("file_name")  # 文件名（如config.xml）

        if not file_name:
            return Response(
                {"error": "缺少参数file_name（需指定XML文件名）"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 拼接完整路径
        base_dir = self.get_base_dir()
        full_file_path = os.path.join(base_dir, file_path, file_name)

        # 验证文件存在且是XML
        if not os.path.exists(full_file_path):
            return Response(
                {"error": f"文件不存在：{full_file_path}"},
                status=status.HTTP_404_NOT_FOUND
            )
        if not file_name.endswith(".xml"):
            return Response(
                {"error": "仅支持读取XML格式文件"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 读取并返回XML内容
        try:
            with open(full_file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            # 设置响应头为XML格式
            return Response(content, content_type="application/xml")
        except Exception as e:
            return Response(
                {"error": f"文件读取失败：{str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=["get"])
    def directory_tree(self, request):
        """
        生成XML存储目录的层级树（仅包含XML文件，过滤系统文件）
        支持角色权限：管理员看完整目录，普通用户看自己的目录
        请求参数：?username=xxx（当前登录用户名，用于权限判断）
        返回：[{label: "目录名", children: [...]}, ...]
        """
        username = request.query_params.get("username")
        if not username:
            return Response(
                {"error": "缺少参数username（需指定当前用户名）"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 1. 判断用户角色
        from dvadmin.system.models import User
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            return Response(
                {"error": f"用户{username}不存在"},
                status=status.HTTP_404_NOT_FOUND
            )

        # 2. 确定目录范围
        base_dir = self.get_base_dir()
        if user.role != "manager":
            target_dir = os.path.join(base_dir, username)
            if not os.path.isdir(target_dir):
                return Response([{"label": f"{username}（目录不存在）", "children": []}])
        else:
            target_dir = base_dir

        # 3. 递归生成目录树（仅保留XML文件和非系统目录）
        def build_tree(current_dir):
            tree = []
            for item in os.listdir(current_dir):

                logger.info(f"item:{{ item}}")
                # 过滤系统文件（如.DS_Store、.git等）
                if item.startswith("."):
                
                    continue
                
                item_path = os.path.join(current_dir, item)
                if item in (".", ".."):
                    continue  # 跳过当前/上级目录
                
                if os.path.isdir(item_path):
                    # 递归处理子目录，并过滤空目录
                    children = build_tree(item_path)
                    if children:  # 仅添加有有效子节点的目录
                        tree.append({
                            "label": item,
                            "children": children
                        })
                elif item.endswith(".xml"):
                    # 仅添加XML文件
                    tree.append({
                        "label": item,
                        "children": []
                    })
            return tree

        # 生成并返回目录树
        tree_data = build_tree(target_dir)
        if user.role != "manager":
            tree_data = [{"label": username, "children": tree_data}]
        return Response(tree_data)


    @action(detail=True, methods=["get"])
    def elements(self, request, pk=None):
        """
        完善：获取指定文档关联的所有XML元素（原有注释接口）
        路径：/api/xmldocuments/{id}/elements/
        返回：文档信息 + 元素数量 + 元素列表
        """
        try:
            document = self.get_object()  # 获取当前文档
            # 查询关联的XML元素（通过DocumentId关联）
            elements = XmlElement.objects.filter(DocumentId=document.DocumentId)
            
            # 若导入了XmlElementListSerializer，用其序列化；否则用默认序列化
            try:
                from dvadmin.system.views.xml_element import XmlElementListSerializer
                element_serializer = XmlElementListSerializer(elements, many=True)
            except ImportError:
                # 若无专用序列化器，用默认ModelSerializer
                class TempXmlElementSerializer(serializers.ModelSerializer):
                    class Meta:
                        model = XmlElement
                        fields = ["ElementId", "ElementTag", "Name", "Guid"]
                element_serializer = TempXmlElementSerializer(elements, many=True)

            return Response({
                "document": XmlDocumentListSerializer(document).data,
                "element_count": elements.count(),
                "elements": element_serializer.data
            })
        except Exception as e:
            return Response(
                {"error": f"获取元素失败：{str(e)}"},
                status=status.HTTP_400_BAD_REQUEST
            )