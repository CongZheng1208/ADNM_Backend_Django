import json
from django.db import connection
from rest_framework import serializers, viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import F
from dvadmin.utils.validator import CustomValidationError
from dvadmin.system.models import XmlElement
# 导入SuccessResponse（通常来自dvadmin的response模块）
from dvadmin.utils.json_response import SuccessResponse, DetailResponse

# from dvadmin.utils.exceptions import ApiException


class XmlElementListSerializer(serializers.ModelSerializer):
    """XML元素列表序列化器，用于列表查询时返回核心字段"""
    class Meta:
        model = XmlElement
        fields = [
            "ElementId", "ElementTag", "ParentElementId", 
            "SiblingIndex", "Name", "Guid"
        ]


class XmlElementDetailSerializer(serializers.ModelSerializer):
    """XML元素详情序列化器，用于详情查询和数据操作"""
    class Meta:
        model = XmlElement
        fields = "__all__"  # 包含所有字段
        read_only_fields = ["ElementId"]  # 主键字段只读


class XmlElementTreeSerializer(serializers.ModelSerializer):
    """带层级结构的序列化器，用于展示元素的父子关系"""
    children = serializers.SerializerMethodField()  # 子元素列表

    class Meta:
        model = XmlElement
        fields = [
            "ElementId", "ElementTag", "ParentElementId", 
            "SiblingIndex", "Attributes", "Name", "Guid", "children"
        ]

    def get_children(self, obj):
        """递归获取当前元素的子元素"""
        # 从上下文获取已查询的所有元素（避免重复查询数据库）
        all_elements = self.context.get("all_elements", [])
        if not all_elements:
            return []
        
        # 筛选当前元素的直接子元素
        child_elements = [e for e in all_elements if e.ParentElementId == obj.ElementId]
        # 递归序列化子元素
        return XmlElementTreeSerializer(
            child_elements, 
            many=True, 
            context={"all_elements": all_elements}
        ).data


class XmlElementViewSet(viewsets.ModelViewSet):
    """
    XML元素接口集：在原有功能基础上增加PHP脚本相关功能
    
    新增功能：
    - GET /api/xmlelements/batch-attributes/：批量查询GUID对应的Attributes
    """
    queryset = XmlElement.objects.all()
    # permission_classes = [IsAuthenticated]  # 仅登录用户可访问
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    
    # 过滤字段（支持精确查询）
    filterset_fields = [
        "ElementId", "ParentElementId", "DocumentId", 
        "Guid", "SrcGuid", "DestGuid"
    ]
    
    # 搜索字段（支持模糊查询）
    search_fields = [
        "ElementTag", "Name", "Attributes", "Guid"
    ]
    
    # 排序字段
    ordering_fields = ["ElementId", "ParentElementId", "SiblingIndex"]
    ordering = ["ElementId"]

    def get_serializer_class(self):
        """根据操作类型选择序列化器"""
        if self.action == "list":
            return XmlElementListSerializer
        elif self.action == "tree" or self.action == "parent":
            return XmlElementTreeSerializer
        return XmlElementDetailSerializer

    def create(self, request, *args, **kwargs):
        """创建元素"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return SuccessResponse(serializer.data, msg="创建成功")

    def retrieve(self, request, *args, **kwargs):
        """获取元素详情"""
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return SuccessResponse(serializer.data)

    def update(self, request, *args, **kwargs):
        """更新元素"""
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return SuccessResponse(serializer.data, msg="更新成功")

    def destroy(self, request, *args, **kwargs):
        """删除元素"""
        instance = self.get_object()
        self.perform_destroy(instance)
        return SuccessResponse(msg="删除成功")

    def list(self, request, *args, **kwargs):
        """获取元素列表"""
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return SuccessResponse(serializer.data)
    
    
    @action(detail=False, methods=["get"])
    def multi_search(self, request):
        """
        多关键词联合查询：支持元素标签、名称、GUID、文档ID等组合查询
        请求参数：
            - element_tag: 元素标签模糊匹配（可选）
            - name: 元素名称模糊匹配（可选）
            - guid: GUID精确匹配（可选，支持多个用逗号分隔）
            - document_id: 文档ID精确匹配（可选，支持多个用逗号分隔）
            - parent_element_id: 父元素ID精确匹配（可选）
            - has_children: 是否有子元素（可选，1=有，0=无）
            - page: 页码（默认1）
            - page_size: 每页条数（默认10）
        返回：分页后的元素列表（支持层级结构切换）
        """
        # 1. 获取请求参数
        element_tag = request.query_params.get("element_tag", "")
        name = request.query_params.get("name", "")
        guid_str = request.query_params.get("guid", "")
        document_id_str = request.query_params.get("document_id", "")
        parent_element_id = request.query_params.get("parent_element_id")
        has_children = request.query_params.get("has_children")  # 1=有子元素，0=无

        # 2. 构建查询条件
        queryset = self.get_queryset()

        # 模糊查询条件
        if element_tag:
            queryset = queryset.filter(ElementTag__icontains=element_tag)
        if name:
            queryset = queryset.filter(Name__icontains=name)

        # 多值精确匹配（逗号分隔）
        if guid_str:
            guids = [g.strip() for g in guid_str.split(",") if g.strip()]
            if guids:
                queryset = queryset.filter(Guid__in=guids)
        if document_id_str:
            document_ids = [int(d.strip()) for d in document_id_str.split(",") if d.strip().isdigit()]
            if document_ids:
                queryset = queryset.filter(DocumentId__in=document_ids)

        # 单值精确匹配
        if parent_element_id is not None and parent_element_id.isdigit():
            queryset = queryset.filter(ParentElementId=int(parent_element_id))

        # 子元素存在性判断（子查询）
        if has_children in ["0", "1"]:
            child_element_ids = XmlElement.objects.values_list("ParentElementId", flat=True).distinct()
            if has_children == "1":
                queryset = queryset.filter(ElementId__in=child_element_ids)
            else:
                queryset = queryset.exclude(ElementId__in=child_element_ids)

        # 3. 分页处理
        page = self.paginate_queryset(queryset)
        if page is not None:
            # 支持返回普通列表或层级结构（通过 query_type 参数控制）
            query_type = request.query_params.get("query_type", "list")  # list/tree
            if query_type == "tree":
                all_elements = list(queryset)  # 缓存所有元素用于层级构建
                serializer = XmlElementTreeSerializer(
                    page, many=True, context={"all_elements": all_elements}
                )
            else:
                serializer = XmlElementListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        # 4. 无分页时返回完整列表
        serializer = XmlElementListSerializer(queryset, many=True)
        return SuccessResponse(serializer.data)

    @action(detail=False, methods=["get"])
    def tree(self, request):
        """获取XML元素的完整层级结构树"""
        # 获取所有元素并缓存（避免递归查询时多次访问数据库）
        all_elements = list(self.get_queryset())
        # 筛选顶级元素（ParentElementId为空的元素）
        root_elements = [e for e in all_elements if e.ParentElementId is None]
        # 序列化层级结构
        serializer = self.get_serializer(
            root_elements, 
            many=True, 
            context={"all_elements": all_elements}
        )
        return SuccessResponse(serializer.data)

    @action(detail=True, methods=["get"])
    def parent(self, request, pk=None):
        """获取指定元素的所有子元素（包含层级结构）"""
        try:
            parent_element = self.get_object()
        except XmlElement.DoesNotExist:
            # 使用ApiException抛出错误（会被全局异常处理器转换为错误响应）
            raise CustomValidationError("元素不存在", code=404)
        
        # 获取所有元素并缓存
        all_elements = list(self.get_queryset())
        # 筛选指定父元素的直接子元素
        child_elements = [e for e in all_elements if e.ParentElementId == parent_element.ElementId]
        # 序列化子元素层级结构
        serializer = self.get_serializer(
            child_elements, 
            many=True, 
            context={"all_elements": all_elements}
        )
        return SuccessResponse(serializer.data)

    @action(detail=False, methods=["post"])
    def batch_attributes(self, request):
        """
        批量查询GUID对应的Attributes（对应PHP的GUID批量查询脚本）
        请求参数：?checkedDPInstanceGuid=GUID1&checkedDPInstanceGuid=GUID2
        返回结果：[attr1, attr2, ...]（与传入GUID顺序一致）
        """
        # 1. 获取前端传入的GUID数组
        # guids = request.query_params.getlist('checkedDPInstanceGuid')
        data = json.loads(request.body)
        guids = data.get('checkedDPInstanceGuid', [])

        if not guids:
            raise Exception("无效的GUID数组，请传入checkedDPInstanceGuid参数", code=400)
        
        # 2. 批量查询instance记录，并关联查询对应的class记录（自连接逻辑）
        instances = XmlElement.objects.filter(Guid__in=guids)
        
        # 3. 构建GUID到Attributes的映射（处理顺序问题）
        guid_to_attr = {}
        for instance in instances:
            # 查找对应的class记录（GuidDef=class.Guid）
            class_element = XmlElement.objects.filter(Guid=instance.GuidDef).first()
            if class_element:
                guid_to_attr[instance.Guid] = class_element.Attributes
            else:
                guid_to_attr[instance.Guid] = None  # 无对应class时返回None
        
        # 4. 按原始GUID顺序整理结果（确保与输入顺序一致）
        results = [guid_to_attr.get(guid, None) for guid in guids]
        
        return SuccessResponse(results)





    @action(detail=False, methods=["get"])
    def get_rp_details(self, request):
        """
        根据ExternalID查询RP详情
        :param external_id: DP.Guid（前端传递的external_id）
        :return: SuccessResponse实例
        """

        external_id = request.query_params["Guid"] 
        # 校验参数
        if not external_id:
            return SuccessResponse(
                data={"error": "缺少参数external_id"},
                # code=400,
                msg="参数错误"
            )
        
        # SQL查询语句
        sql = """
        SELECT 
            RP.Name as RPName,
            RP.Guid as RPGuid,
            RPClass.Attributes as ClassAttributes,
            RPClassPort.Attributes as ClassPortAttributes,
            RPPort.Name as RPPortName,
            RPComponent.Name as RPComponentName
        FROM 
            dvadmin_itnt_xmlelement AS DP 
        LEFT JOIN 
            dvadmin_itnt_xmlelement AS Pub_Ref ON Pub_Ref.SrcGuid = DP.Guid
        LEFT JOIN 
            dvadmin_itnt_xmlelement AS RP ON RP.ElementId = Pub_Ref.ParentElementId
        LEFT JOIN 
            dvadmin_itnt_xmlelement AS RPClass ON RPClass.Guid = RP.GuidDef
        LEFT JOIN 
            dvadmin_itnt_xmlelement AS RPClassPort ON RPClassPort.ElementId = RPClass.ParentElementId
        LEFT JOIN 
            dvadmin_itnt_xmlelement AS RPPort ON RPPort.ElementId = RP.ParentElementId
        LEFT JOIN 
            dvadmin_itnt_xmlelement AS RPComponent ON RPComponent.ElementId = RPPort.ParentElementId
        WHERE 
            DP.Guid = %s
            AND RP.documentID BETWEEN 468 AND 500;
        """
        
        try:
            with connection.cursor() as cursor:
                cursor.execute(sql, [external_id])
                # 处理查询结果
                columns = [col[0] for col in cursor.description]
                results = [dict(zip(columns, row)) for row in cursor.fetchall()]
            
            if not results:
                return SuccessResponse(
                    data={"warning": "未查询到RP详情数据"},
                    msg="查询成功但无数据"
                )
            
            # 解析第一条数据
            rp_data = results[0]
            
            # 解析ClassAttributes（假设为JSON格式）
            class_attributes = rp_data.get('ClassAttributes', '{}')
            try:
                class_attrs = json.loads(class_attributes)
            except json.JSONDecodeError:
                class_attrs = {}
            
            # 构造返回数据
            return SuccessResponse(
                data={
                    "rpName": rp_data.get('RPName'),
                    "rpGuid": rp_data.get('RPGuid'),
                    "rpFullName": f"{rp_data.get('RPComponentName') or ''}.{rp_data.get('RPPortName') or ''}.{rp_data.get('RPName') or ''}".strip('.'),
                    "updateRates": class_attrs.get('UpdateRates'),
                    "recordingRates": class_attrs.get('RecordingRates'),
                    "resolution": class_attrs.get('Resolution')
                },
                msg="查询RP详情成功"
            )
        
        except Exception as e:
            return SuccessResponse(
                data={"error": f"查询失败：{str(e)}"},
                # code=500,
                msg="服务器内部错误"
            )
