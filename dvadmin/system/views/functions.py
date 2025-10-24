import json
import logging
import os
from rest_framework import viewsets, filters
from django.db.models import Prefetch
from django.db import transaction 
from django.db import connection
from datetime import datetime  # 新增：导入datetime用于生成时间戳
from rest_framework.decorators import action
from dvadmin.utils.json_response import ErrorResponse, DetailResponse, SuccessResponse
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import serializers
from dvadmin.system.models import Functions, RpFunctions, DpFunctions, XmlElement, XmlDocument, RpDocuments, DpDocuments
logger = logging.getLogger(__name__)

OUTPUT_DIR = "/Users/congzheng/Desktop/ADNM_FOR_deploy/backend/dvadmin/system/output/"


# 新增：用于快速提取元素信息的工具函数（避免重复代码）
def get_element_info(element):
    """工具函数：提取XmlElement核心信息，保持数据格式统一"""
    return {
        "ElementId": element.ElementId,
        "ElementTag": element.ElementTag,
        "Name": element.Name,
        "Guid": element.Guid,
        "ParentElementId": element.ParentElementId,
        "Attributes": element.Attributes,
        "DocumentId": element.DocumentId.DocumentId if element.DocumentId else None  # 补充关联文档ID
    }

# ------------------------------ 原有序列化器代码保持不变 ------------------------------
class XmlDocumentBriefSerializer(serializers.ModelSerializer):
    """XML文档简要信息序列化器"""
    class Meta:
        model = XmlDocument
        fields = ['DocumentId', 'FileName', 'full_path']


class XmlElementBriefSerializer(serializers.ModelSerializer):
    """XML元素简要信息序列化器"""
    class Meta:
        model = XmlElement
        fields = ['ElementId', 'ElementTag', 'Name', 'Guid']


class FunctionSerializer(serializers.ModelSerializer):
    """函数基本信息序列化器，用于创建和更新"""
    class Meta:
        model = Functions
        fields = ['Id', 'FunctionName', 'Description', 'Expression', 'DocumentId', 'CreatedAt', 'UpdatedAt']
        read_only_fields = ['Id', 'CreatedAt', 'UpdatedAt']


class FunctionDetailSerializer(serializers.ModelSerializer):
    """函数详细信息序列化器，包含关联文档信息"""
    DocumentId = XmlDocumentBriefSerializer(read_only=True)
    document_id = serializers.IntegerField(write_only=True, source='DocumentId.DocumentId', required=False, allow_null=True)
    
    class Meta:
        model = Functions
        fields = ['Id', 'FunctionName', 'Description', 'Expression', 'DocumentId', 'document_id', 'CreatedAt', 'UpdatedAt']
        read_only_fields = ['Id', 'CreatedAt', 'UpdatedAt']


class RpFunctionsSerializer(serializers.ModelSerializer):
    """RP与函数关系序列化器"""
    rp_id = XmlElementBriefSerializer(read_only=True)
    function_id = FunctionSerializer(read_only=True)
    rp_element_id = serializers.IntegerField(write_only=True, source='rp_id.ElementId')
    function_element_id = serializers.IntegerField(write_only=True, source='function_id.Id')
    
    class Meta:
        model = RpFunctions
        fields = ['id', 'rp_id', 'function_id', 'rp_element_id', 'function_element_id', 'relation_note']
        read_only_fields = ['id']


class DpFunctionsSerializer(serializers.ModelSerializer):
    """DP与函数关系序列化器"""
    dp_id = XmlElementBriefSerializer(read_only=True)
    function_id = FunctionSerializer(read_only=True)
    dp_element_id = serializers.IntegerField(write_only=True, source='dp_id.ElementId')
    function_element_id = serializers.IntegerField(write_only=True, source='function_id.Id')
    
    class Meta:
        model = DpFunctions
        fields = ['id', 'dp_id', 'function_id', 'dp_element_id', 'function_element_id', 'relation_note']
        read_only_fields = ['id']


# 批量操作序列化器（原有代码保持不变）
class BatchRpRelationSerializer(serializers.Serializer):
    """批量处理RP关联序列化器"""
    relations = serializers.ListField(
        child=serializers.DictField(
            child=serializers.CharField(),
            allow_empty=False
        ),
        allow_empty=False
    )


class BatchDpRelationSerializer(serializers.Serializer):
    """批量处理DP关联序列化器"""
    relations = serializers.ListField(
        child=serializers.DictField(
            child=serializers.CharField(),
            allow_empty=False
        ),
        allow_empty=False
    )


# ------------------------------ 原有FunctionViewSet代码 + 新增接口 ------------------------------
class FunctionViewSet(viewsets.ModelViewSet):
    """
    函数视图集，提供函数的CRUD操作及关联数据查询
    支持批量添加/删除RP和DP关联关系
    """
    queryset = Functions.objects.all().order_by('Id')
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['DocumentId', 'FunctionName']
    search_fields = ['FunctionName', 'Description', 'Expression']
    ordering_fields = ['Id', 'FunctionName', 'CreatedAt', 'UpdatedAt']
    
    def get_serializer_class(self):
        """根据不同操作返回不同的序列化器"""
        if self.action == 'retrieve' or self.action == 'list':
            return FunctionDetailSerializer
        return FunctionSerializer

    # ------------------------------ 原有重写ModelViewSet默认方法（create/retrieve等）保持不变 ------------------------------
    def create(self, request, *args, **kwargs):
        """创建函数：替换为SuccessResponse/ErrorResponse"""
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return SuccessResponse(data=serializer.data, msg="函数创建成功")
        # 序列化器验证失败返回错误信息
        return ErrorResponse(msg=serializer.errors, code=400)

    def retrieve(self, request, *args, **kwargs):
        """获取单个函数：替换为DetailResponse"""
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return DetailResponse(data=serializer.data, msg="函数详情获取成功")

    def list(self, request, *args, **kwargs):
        """获取函数列表：替换为DetailResponse（带分页）"""
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True)
        return DetailResponse(data=serializer.data, msg="函数列表获取成功")

    def update(self, request, *args, **kwargs):
        """全量更新函数：替换为SuccessResponse/ErrorResponse"""
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        
        if serializer.is_valid():
            serializer.save()
            return SuccessResponse(data=serializer.data, msg="函数更新成功")
        return ErrorResponse(msg=serializer.errors, code=400)

    def partial_update(self, request, *args, **kwargs):
        """部分更新函数：复用update方法的逻辑，自动走partial=True"""
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        """删除函数：替换为SuccessResponse/ErrorResponse"""
        instance = self.get_object()
        self.perform_destroy(instance)
        return SuccessResponse(msg="函数删除成功")

    # ------------------------------ 原有自定义Action（related_rps/add_rp_relation等）保持不变 ------------------------------
    @action(detail=True, methods=['get'])
    def related_rps(self, request, pk=None):
        """获取指定函数关联的所有RP元素：替换为DetailResponse"""
        function = self.get_object()
        rp_relations = RpFunctions.objects.filter(function_id=function)
        serializer = RpFunctionsSerializer(rp_relations, many=True)
        return DetailResponse(data=serializer.data, msg="函数关联RP元素获取成功")

    @action(detail=True, methods=['get'])
    def related_dps(self, request, pk=None):
        """获取指定函数关联的所有DP元素：替换为DetailResponse"""
        function = self.get_object()
        dp_relations = DpFunctions.objects.filter(function_id=function)
        serializer = DpFunctionsSerializer(dp_relations, many=True)
        return DetailResponse(data=serializer.data, msg="函数关联DP元素获取成功")

    @action(detail=True, methods=['post'])
    def add_rp_relation(self, request, pk=None):
        """为函数添加单个RP元素关联"""
        function = self.get_object()
        rp_id = request.data.get('rp_id')
        
        if not rp_id:
            return ErrorResponse(msg="rp_id is required", code=400)
            
        try:
            rp_element = XmlElement.objects.get(ElementId=rp_id)
        except XmlElement.DoesNotExist:
            return ErrorResponse(msg=f"RP element with id {rp_id} does not exist", code=404)
            
        # 检查是否已存在关联
        relation_exists = RpFunctions.objects.filter(
            function_id=function, 
            rp_id=rp_element
        ).exists()
        
        if relation_exists:
            return ErrorResponse(msg="This RP relation already exists", code=400)
            
        # 创建新关联
        relation = RpFunctions.objects.create(
            function_id=function,
            rp_id=rp_element,
            relation_note=request.data.get('relation_note', '')
        )
        
        return SuccessResponse(
            data=RpFunctionsSerializer(relation).data,
            msg="RP关联添加成功"
        )

    @action(detail=True, methods=['post'])
    def add_dp_relation(self, request, pk=None):
        """为函数添加单个DP元素关联"""
        function = self.get_object()
        dp_id = request.data.get('dp_id')
        
        if not dp_id:
            return ErrorResponse(msg="dp_id is required", code=400)
            
        try:
            dp_element = XmlElement.objects.get(ElementId=dp_id)
        except XmlElement.DoesNotExist:
            return ErrorResponse(msg=f"DP element with id {dp_id} does not exist", code=404)
            
        # 检查是否已存在关联
        relation_exists = DpFunctions.objects.filter(
            function_id=function, 
            dp_id=dp_element
        ).exists()
        
        if relation_exists:
            return ErrorResponse(msg="This DP relation already exists", code=400)
            
        # 创建新关联
        relation = DpFunctions.objects.create(
            function_id=function,
            dp_id=dp_element,
            relation_note=request.data.get('relation_note', '')
        )
        
        return SuccessResponse(
            data=DpFunctionsSerializer(relation).data,
            msg="DP关联添加成功"
        )

    @action(detail=True, methods=['delete'])
    def remove_rp_relation(self, request, pk=None):
        """移除函数与单个RP元素的关联"""
        function = self.get_object()
        rp_id = request.data.get('rp_id')
        
        if not rp_id:
            return ErrorResponse(msg="rp_id is required", code=400)
            
        try:
            relation = RpFunctions.objects.get(
                function_id=function, 
                rp_id__ElementId=rp_id
            )
            relation.delete()
            return SuccessResponse(msg="RP关联移除成功")
        except RpFunctions.DoesNotExist:
            return ErrorResponse(msg="This RP relation does not exist", code=404)

    @action(detail=True, methods=['delete'])
    def remove_dp_relation(self, request, pk=None):
        """移除函数与单个DP元素的关联"""
        function = self.get_object()
        dp_id = request.data.get('dp_id')
        
        if not dp_id:
            return ErrorResponse(msg="dp_id is required", code=400)
            
        try:
            relation = DpFunctions.objects.get(
                function_id=function, 
                dp_id__ElementId=dp_id
            )
            relation.delete()
            return SuccessResponse(msg="DP关联移除成功")
        except DpFunctions.DoesNotExist:
            return ErrorResponse(msg="This DP relation does not exist", code=404)

    # 批量添加/删除RP/DP关联（原有代码保持不变）
    @action(detail=True, methods=['post'])
    def batch_add_rp_relations(self, request, pk=None):
        """批量添加RP关联关系"""
        function = self.get_object()
        serializer = BatchRpRelationSerializer(data=request.data)
        
        if not serializer.is_valid():
            return ErrorResponse(msg=serializer.errors, code=400)
            
        relations = serializer.validated_data['relations']
        created_count = 0
        skipped_count = 0
        errors = []
        
        for rel in relations:
            rp_id = rel.get('rp_id')
            relation_note = rel.get('relation_note', '')
            
            if not rp_id:
                errors.append(f"缺少rp_id参数: {rel}")
                skipped_count += 1
                continue
                
            try:
                rp_element = XmlElement.objects.get(ElementId=rp_id)
                if RpFunctions.objects.filter(function_id=function, rp_id=rp_element).exists():
                    errors.append(f"RP关联已存在: RP ID {rp_id}")
                    skipped_count += 1
                    continue
                RpFunctions.objects.create(
                    function_id=function,
                    rp_id=rp_element,
                    relation_note=relation_note
                )
                created_count += 1
                
            except XmlElement.DoesNotExist:
                errors.append(f"RP元素不存在: ID {rp_id}")
                skipped_count += 1
            except Exception as e:
                errors.append(f"处理RP ID {rp_id} 时出错: {str(e)}")
                skipped_count += 1
        
        result = {
            'created': created_count,
            'skipped': skipped_count,
            'total': len(relations)
        }
        if errors:
            result['errors'] = errors
            
        return SuccessResponse(
            data=result,
            msg=f"批量添加完成，成功{created_count}个，跳过{skipped_count}个"
        )

    @action(detail=True, methods=['post'])
    def batch_add_dp_relations(self, request, pk=None):
        """批量添加DP关联关系"""
        function = self.get_object()
        serializer = BatchDpRelationSerializer(data=request.data)
        
        if not serializer.is_valid():
            return ErrorResponse(msg=serializer.errors, code=400)
            
        relations = serializer.validated_data['relations']
        created_count = 0
        skipped_count = 0
        errors = []
        
        for rel in relations:
            dp_id = rel.get('dp_id')
            relation_note = rel.get('relation_note', '')
            
            if not dp_id:
                errors.append(f"缺少dp_id参数: {rel}")
                skipped_count += 1
                continue
                
            try:
                dp_element = XmlElement.objects.get(ElementId=dp_id)
                if DpFunctions.objects.filter(function_id=function, dp_id=dp_element).exists():
                    errors.append(f"DP关联已存在: DP ID {dp_id}")
                    skipped_count += 1
                    continue
                DpFunctions.objects.create(
                    function_id=function,
                    dp_id=dp_element,
                    relation_note=relation_note
                )
                created_count += 1
                
            except XmlElement.DoesNotExist:
                errors.append(f"DP元素不存在: ID {dp_id}")
                skipped_count += 1
            except Exception as e:
                errors.append(f"处理DP ID {dp_id} 时出错: {str(e)}")
                skipped_count += 1
        
        result = {
            'created': created_count,
            'skipped': skipped_count,
            'total': len(relations)
        }
        if errors:
            result['errors'] = errors
            
        return SuccessResponse(
            data=result,
            msg=f"批量添加完成，成功{created_count}个，跳过{skipped_count}个"
        )

    @action(detail=True, methods=['delete'])
    def batch_remove_rp_relations(self, request, pk=None):
        """批量删除RP关联关系"""
        function = self.get_object()
        rp_ids = request.data.get('rp_ids', [])
        
        if not rp_ids or not isinstance(rp_ids, list):
            return ErrorResponse(msg="请提供有效的rp_ids列表", code=400)
        

    




    @action(detail=False, methods=['get'])
    def get_ATA_related_data_sql(self, request):
        """
        根据Level2查询关联的文档、函数、RP/DP元素
        新增：为每个函数计算DPremote（基于函数关联的RP元素）
        """
        # 1. 校验必传参数
        level2 = request.query_params.get('level2')
        if not level2:
            return ErrorResponse(msg="缺少必传参数：level2", code=400)

        # 2. 查询Level2匹配的文档
        documents = XmlDocument.objects.filter(Level2=level2)

        # 3. 无匹配文档时返回空结果
        if not documents.exists():
            return SuccessResponse(
                data={"Name": level2, "Children": [], "msg": f"无Level2为「{level2}」的文档"},
                msg="查询成功（无数据）"
            )

        # 4. 组装数据
        result_children = []
        for doc in documents:
            # 4.1 获取当前文档关联的函数，并为每个函数计算DPremote
            functions = Functions.objects.filter(DocumentId=doc.DocumentId)
            doc_all_functions = []
            
            for func in functions:
                # 函数关联的DP（从DpFunctions获取）
                dp_relations = DpFunctions.objects.filter(function_id=func.Id)
                func_dps = [get_element_info(rel.dp_id) for rel in dp_relations]
                
                # 函数关联的RP（从RpFunctions获取）
                rp_relations = RpFunctions.objects.filter(function_id=func.Id)
                func_rps = [get_element_info(rel.rp_id) for rel in rp_relations]
                
                # 计算当前函数的DPremote（基于函数自身关联的RP）
                func_rp_guids = [rp["Guid"] for rp in func_rps if rp["Guid"]]
                func_dp_remote = []
                
                if func_rp_guids:
                    with connection.cursor() as cursor:
                        cursor.execute("""
                            SELECT 
                                dp.ElementId, dp.ElementTag, dp.Name, dp.Guid, 
                                dp.ParentElementId, dp.Attributes, dp.DocumentId
                            FROM 
                                dvadmin_itnt_xmlelement AS rp
                            LEFT JOIN 
                                dvadmin_itnt_xmlelement AS pub_ref ON pub_ref.ParentElementId = rp.ElementId
                            LEFT JOIN 
                                dvadmin_itnt_xmlelement AS dp ON dp.Guid = pub_ref.SrcGuid
                            WHERE 
                                rp.Guid IN %s AND dp.ElementId IS NOT NULL;
                        """, (tuple(func_rp_guids),))
                        columns = [col[0] for col in cursor.description]
                        func_dp_remote = [dict(zip(columns, row)) for row in cursor.fetchall()]
                    
                    # 函数级DPremote去重
                    func_dp_remote_unique = []
                    func_dp_remote_ids = set()
                    for dp in func_dp_remote:
                        if dp["ElementId"] not in func_dp_remote_ids:
                            func_dp_remote_ids.add(dp["ElementId"])
                            func_dp_remote_unique.append(dp)
                    func_dp_remote = func_dp_remote_unique
                
                # 组装函数数据（包含自身的DPremote）
                doc_all_functions.append({
                    "FunctionID": func.Id,
                    "Expression": func.Expression,
                    "FunctionName": func.FunctionName,
                    "DP": func_dps,
                    "RP": func_rps,
                    "DPremote": func_dp_remote  # 新增：函数级DPremote
                })

            # 4.2 从RpDocuments获取当前文档关联的所有RP元素
            rp_doc_relations = RpDocuments.objects.filter(document_id=doc.DocumentId)
            unique_rps = [get_element_info(rel.rp_id) for rel in rp_doc_relations]
            
            # 4.3 从DpDocuments获取当前文档关联的所有DP元素
            dp_doc_relations = DpDocuments.objects.filter(document_id=doc.DocumentId)
            unique_dps = [get_element_info(rel.dp_id) for rel in dp_doc_relations]

            # 4.4 计算文档级DPremote（基于文档关联的RP）
            rp_guid_list = [rp["Guid"] for rp in unique_rps if rp["Guid"]]
            dp_remote_list = []
            
            if rp_guid_list:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT 
                            dp.ElementId, dp.ElementTag, dp.Name, dp.Guid, 
                            dp.ParentElementId, dp.Attributes, dp.DocumentId
                        FROM 
                            dvadmin_itnt_xmlelement AS rp
                        LEFT JOIN 
                            dvadmin_itnt_xmlelement AS pub_ref ON pub_ref.ParentElementId = rp.ElementId
                        LEFT JOIN 
                            dvadmin_itnt_xmlelement AS dp ON dp.Guid = pub_ref.SrcGuid
                        WHERE 
                            rp.Guid IN %s AND dp.ElementId IS NOT NULL;
                    """, (tuple(rp_guid_list),))
                    columns = [col[0] for col in cursor.description]
                    dp_remote_list = [dict(zip(columns, row)) for row in cursor.fetchall()]

                # 文档级DPremote去重
                dp_remote_unique = []
                dp_remote_id_set = set()
                for dp in dp_remote_list:
                    if dp["ElementId"] not in dp_remote_id_set:
                        dp_remote_id_set.add(dp["ElementId"])
                        dp_remote_unique.append(dp)
                dp_remote_list = dp_remote_unique

            # 4.5 组装文档数据
            result_children.append({
                "documentID": doc.DocumentId,
                "Name": doc.FileName,
                "DP": unique_dps,
                "RP": unique_rps,
                "DPremote": dp_remote_list,  # 文档级DPremote
                "Functions": doc_all_functions  # 函数列表（每个函数含自身DPremote）
            })

        return SuccessResponse(
            data={"Name": level2, "Children": result_children},
            msg=f"查询成功，共找到{len(result_children)}个文档"
        )



    # 其他已有代码...
        
    @action(detail=False, methods=['post'])
    def post_ATA_related_data_sql(self, request):
        """修复新增函数时refresh_from_db失败问题"""
        try:
            data = request.data
            level2 = data.get("Name")
            children = data.get("Children", [])
            if not level2 or not isinstance(children, list):
                return ErrorResponse(msg="JSON格式错误：缺少Name或Children字段", code=400)
        except Exception as e:
            logger.error(f"JSON解析失败：{str(e)}", exc_info=True)
            return ErrorResponse(msg=f"解析JSON失败：{str(e)}", code=400)

        current_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        stats = {
            "updated_documents": 0,
            "created_functions": 0,
            "updated_functions": 0,
            "total_relations_updated": 0,
            "invalid_func_ids": [],
            "invalid_func_id_reasons": []
        }

        try:
            with transaction.atomic():
                for doc_item in children:
                    # 文档ID处理（略，与之前一致）
                    doc_id = doc_item.get("documentID")
                    if not doc_id:
                        return ErrorResponse(msg=f"文档缺少documentID：{doc_item}", code=400)
                    try:
                        doc_id = int(doc_id)
                    except (ValueError, TypeError):
                        return ErrorResponse(msg=f"文档ID格式错误：{doc_id}", code=400)
                    try:
                        xml_doc = XmlDocument.objects.get(DocumentId=doc_id)
                        stats["updated_documents"] += 1
                    except XmlDocument.DoesNotExist:
                        return ErrorResponse(msg=f"XML文档不存在：{doc_id}", code=404)

                    # 处理文档-DP/RP关系（略，与之前一致）
                    dp_list = doc_item.get("DP", [])
                    dp_count = self._process_doc_element_relation(
                        doc_id=doc_id, element_list=dp_list,
                        relation_model=DpDocuments, element_type="DP",
                        timestamp=current_timestamp
                    )
                    stats["total_relations_updated"] += dp_count

                    rp_list = doc_item.get("RP", [])
                    rp_count = self._process_doc_element_relation(
                        doc_id=doc_id, element_list=rp_list,
                        relation_model=RpDocuments, element_type="RP",
                        timestamp=current_timestamp
                    )
                    stats["total_relations_updated"] += rp_count

                    # 处理函数（核心修复：新增函数逻辑）
                    function_list = doc_item.get("Functions", [])
                    for func_item in function_list:
                        func_name = func_item.get("FunctionName")
                        if not func_name:
                            return ErrorResponse(msg=f"函数缺少FunctionName：{func_item}", code=400)
                        func_expr = func_item.get("Expression", "")
                        func_desc = func_item.get("Description", f"自动维护于 {current_timestamp}")
                        func_id = func_item.get("FunctionID")

                        function = None
                        if func_id is not None:
                            # 函数ID处理（强制整数+校验）
                            try:
                                func_id = int(func_id)
                            except (ValueError, TypeError):
                                stats["invalid_func_ids"].append(str(func_id))
                                stats["invalid_func_id_reasons"].append(f"格式错误：{func_id}")
                            else:
                                try:
                                    function = Functions.objects.get(Id=func_id)
                                except Functions.DoesNotExist:
                                    stats["invalid_func_ids"].append(str(func_id))
                                    stats["invalid_func_id_reasons"].append(f"不存在：{func_id}")

                        if function is not None:
                            # 更新现有函数
                            function.FunctionName = func_name
                            function.Expression = func_expr
                            function.Description = func_desc
                            function.DocumentId = xml_doc
                            function.save()
                            stats["updated_functions"] += 1
                        else:
                            # ------------------------------ 核心修复：新增函数逻辑 ------------------------------
                            # AutoField主键：save()后会自动生成Id，无需refresh_from_db
                            function = Functions.objects.create(
                                FunctionName=func_name,
                                Expression=func_expr,
                                Description=func_desc,
                                DocumentId=xml_doc
                            )
                            # 验证：打印ID确认是否生成（可选，用于调试）
                            logger.info(f"新增函数成功，ID：{function.Id}")
                            stats["created_functions"] += 1

                        # 处理函数-DP/RP关系（此时function.Id已有效）
                        func_dp_list = func_item.get("DP", [])
                        dp_func_count = self._process_func_element_relation(
                            function=function, element_list=func_dp_list,
                            relation_model=DpFunctions, element_type="DP",
                            timestamp=current_timestamp
                        )
                        stats["total_relations_updated"] += dp_func_count

                        func_rp_list = func_item.get("RP", [])
                        rp_func_count = self._process_func_element_relation(
                            function=function, element_list=func_rp_list,
                            relation_model=RpFunctions, element_type="RP",
                            timestamp=current_timestamp
                        )
                        stats["total_relations_updated"] += rp_func_count

            # 响应逻辑（略，与之前一致）
            msg = f"处理完成：文档{stats['updated_documents']}个，新增函数{stats['created_functions']}个，更新{stats['updated_functions']}个"
            if stats["invalid_func_ids"]:
                invalid_info = "\n".join([f"ID:{id}→{reason}" for id, reason in zip(stats["invalid_func_ids"], stats["invalid_func_id_reasons"])])
                msg += f"；无效ID：\n{invalid_info}"
            return SuccessResponse(data={"Level2": level2, "Timestamp": current_timestamp, "stats": stats}, msg=msg)

        except Exception as e:
            logger.error(f"接口执行失败：{str(e)}", exc_info=True)
            return ErrorResponse(msg=f"执行失败：{str(e)}", code=500)
    

    # 工具方法保持不变
    def _process_doc_element_relation(self, doc_id, element_list, relation_model, element_type, timestamp):
        relation_model.objects.filter(document_id=doc_id).delete()
        relations_to_create = []
        for elem in element_list:
            try:
                elem_guid = elem.get("Guid")
                elem_id = self._get_element_id_by_guid(elem_guid, element_type)
                relation_note = f"[{timestamp}] 自动维护：{element_type}-文档{doc_id} (元素Guid：{elem_guid})"
                relations_to_create.append(
                    relation_model(
                        document_id_id=doc_id,**{f"{element_type.lower()}_id_id": elem_id},
                        relation_note=relation_note
                    )
                )
            except ValueError as e:
                raise ValueError(f"处理{element_type}元素时出错：{str(e)}")
        if relations_to_create:
            relation_model.objects.bulk_create(relations_to_create)
        return len(relations_to_create)

    def _process_func_element_relation(self, function, element_list, relation_model, element_type, timestamp):
        relation_model.objects.filter(function_id=function).delete()
        relations_to_create = []
        for elem in element_list:
            try:
                elem_guid = elem.get("Guid")
                elem_id = self._get_element_id_by_guid(elem_guid, element_type)
                relation_note = f"[{timestamp}] 自动维护：函数{function.Id}-{element_type} (元素Guid：{elem_guid})"
                relations_to_create.append(
                    relation_model(
                        function_id=function,
                        **{f"{element_type.lower()}_id_id": elem_id},
                        relation_note=relation_note
                    )
                )
            except ValueError as e:
                raise ValueError(f"处理函数{function.Id}的{element_type}元素时出错：{str(e)}")
        if relations_to_create:
            relation_model.objects.bulk_create(relations_to_create)
        return len(relations_to_create)

    def _get_element_id_by_guid(self, element_guid, element_type):
        if not element_guid:
            raise ValueError(f"{element_type}元素缺少Guid")
        try:
            element = XmlElement.objects.get(Guid=element_guid)
            return element.ElementId
        except XmlElement.DoesNotExist:
            raise ValueError(f"{element_type}元素不存在（Guid：{element_guid}）")
        except XmlElement.MultipleObjectsReturned:
            raise ValueError(f"{element_type}元素Guid重复（Guid：{element_guid}）")
    


    
    @action(detail=False, methods=['get'])
    def get_ATA_related_data_json(self, request):
            # 2. 获取level2查询参数
        level2 = request.query_params.get("level2")
        if not level2 or not isinstance(level2, str):
            return ErrorResponse({
                "code": 400,
                "msg": "参数错误，level2为必填字符串",
                "data": None
            })
        
        # 3. 构建文件路径（level2+.json）
        file_name = f"{level2.strip()}.json"
        file_path = os.path.join(OUTPUT_DIR, file_name)
        
        # 4. 检查文件是否存在
        if not os.path.exists(file_path):
                # 文件不存在时，返回指定的固定数据结构
                return SuccessResponse({
                    "Name": level2,
                    "Children": [
                    
                    ]
                })
        
        # 5. 读取文件并返回数据
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                file_data = json.load(f)
            
            return SuccessResponse(
                file_data
            )
        
        except json.JSONDecodeError:
            return ErrorResponse({
                "code": 500,
                "msg": f"文件格式错误，非标准JSON：{file_name}",
                "data": None
            })
        except Exception as e:
            return ErrorResponse({
                "code": 500,
                "msg": f"文件读取失败：{str(e)}",
                "data": None
            })




    @action(detail=False, methods=['post'])
    def post_ATA_related_data_json(self, request):
            # 1. 校验请求方法
        if request.method != "POST":
            return ErrorResponse({
                "code": 405,
                "msg": "请求方法错误，仅支持POST",
                "data": None
            })
        
        # 2. 解析请求数据（支持JSON和表单格式）
        try:
            # 优先解析JSON格式（推荐前端用JSON传参）
            data = json.loads(request.body)
        except json.JSONDecodeError:
            # 若不是JSON，解析表单数据
            data = request.POST.dict()  # 表单数据转字典
        
        # 3. 读取Name属性（校验必填项）
        name = data.get("Name")
        if not name or not isinstance(name, str):
            return ErrorResponse({
                "code": 400,
                "msg": "参数错误，Name属性为必填字符串",
                "data": None
            })
        
        # 4. 构建文件路径（Name+.json）
        file_name = f"{name.strip()}.json"
        file_path = os.path.join(OUTPUT_DIR, file_name)
        
        # 5. 保存数据到JSON文件
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                # 缩进2便于阅读，ensure_ascii=False支持中文
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            return SuccessResponse({
                "code": 200,
                "msg": "数据保存成功",
                "data": {
                    "file_path": file_path,
                    "saved_data": data
                }
            })
        
        except Exception as e:
            return ErrorResponse({
                "code": 500,
                "msg": f"文件保存失败：{str(e)}",
                "data": None
            })

  

  