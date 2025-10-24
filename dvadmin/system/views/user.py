import hashlib
import logging

from django.contrib.auth.hashers import make_password, check_password
from django_restql.fields import DynamicSerializerMethodField
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from django.db import connection
from django.db.models import Q
from application import dispatch
from dvadmin.system.models import Users, Role
from dvadmin.system.views.role import RoleSerializer
from dvadmin.utils.json_response import ErrorResponse, DetailResponse, SuccessResponse
from dvadmin.utils.serializers import CustomModelSerializer
from dvadmin.utils.validator import CustomUniqueValidator
from dvadmin.utils.viewset import CustomModelViewSet

logger = logging.getLogger(__name__)


class UserSerializer(CustomModelSerializer):
    """
    用户管理-序列化器
    """
    # role_info = DynamicSerializerMethodField()  # 角色详情

    class Meta:
        model = Users
        read_only_fields = ["id"]
        exclude = ["password"]
        extra_kwargs = {
            "mobile": {"required": False},
        }

    # def get_role_info(self, instance, parsed_query):
    #     """获取用户关联的角色详情（使用user_roles）"""
    #     roles = instance.user_roles.all()  # 使用user_roles（模型中定义的反向关联）
    #     serializer = RoleSerializer(
    #         roles,
    #         many=True,
    #         parsed_query=parsed_query
    #     )
    #     return serializer.data

class UserCreateSerializer(CustomModelSerializer):
    """
    用户新增-序列化器（修复角色关联错误）
    """
    username = serializers.CharField(
        max_length=50,
        validators=[CustomUniqueValidator(queryset=Users.objects.all(), message="账号必须唯一")]
    )
    password = serializers.CharField(required=False, write_only=True)


    def validate_password(self, value):
        if not value:
            value = "admin123456"
        return hashlib.md5(value.encode(encoding="UTF-8")).hexdigest()

    def save(self, **kwargs):

        # 保存用户基本信息（此时validated_data中已无role_ids，不会报错）
        user = super().save(** kwargs)
        user.set_password(self.validated_data["password"])
        user.save()

        return user

    class Meta:
        model = Users
        fields = ["id", "username"]
        read_only_fields = ["id"]
        extra_kwargs = {"mobile": {"required": False}}


class UserUpdateSerializer(CustomModelSerializer):
    """
    用户修改-序列化器（支持角色关联修改）
    """
    username = serializers.CharField(
        max_length=50,
        validators=[
            CustomUniqueValidator(queryset=Users.objects.all(), message="账号必须唯一")
        ],
    )

    def validate_is_active(self, value):
        """激活状态变更时重置登录错误次数（原有逻辑保留）"""
        if value:
            self.initial_data["login_error_count"] = 0
        return value

    # 新增：验证角色ID是否有效（可选，增强健壮性）
    def validate_role_ids(self, value):
        # 检查传入的角色ID是否存在且状态为启用（根据Role模型的status字段）
        valid_roles = Role.objects.filter(id__in=value, status=True)
        if len(valid_roles) != len(value):
            # 找出无效的角色ID
            invalid_ids = [str(rid) for rid in value if not Role.objects.filter(id=rid, status=True).exists()]
            raise serializers.ValidationError(f"无效或禁用的角色ID：{','.join(invalid_ids)}")
        return value

    def update(self, instance, validated_data):
        instance = super().update(instance, validated_data)
        return instance

    class Meta:
        model = Users
        read_only_fields = ["id", "password"]  # 密码不可修改（单独通过改密接口处理）
        fields = ["username"]
        extra_kwargs = {
            "mobile": {"required": False},
        }

class UserInfoUpdateSerializer(CustomModelSerializer):
    """
    个人信息修改-序列化器
    """
    mobile = serializers.CharField(
        max_length=50,
        validators=[
            CustomUniqueValidator(queryset=Users.objects.all(), message="手机号必须唯一"),
        ],
        allow_blank=True
    )

    class Meta:
        model = Users
        fields = ['email', 'mobile', 'avatar', 'name', 'gender']
        extra_kwargs = {
            "mobile": {"required": False},
        }

class UserViewSet(CustomModelViewSet):
    """
    用户接口
    """
    # queryset = Users.objects.exclude(is_superuser=1).all()
    queryset = Users.objects.all()
    serializer_class = UserSerializer
    create_serializer_class = UserCreateSerializer
    update_serializer_class = UserUpdateSerializer
    filter_fields = ["name", "username", "last_login",]
    search_fields = ["username"]  # 使用user_roles__name搜索

    @action(methods=["GET"], detail=False, permission_classes=[IsAuthenticated])
    def user_info(self, request):
        """获取当前用户信息（使用user_roles）"""
        user = request.user
        result = {
            "id": user.id,
            "username": user.username,
        }
        if hasattr(connection, 'tenant'):
            result['tenant_id'] = connection.tenant.id if connection.tenant else None
            result['tenant_name'] = connection.tenant.name if connection.tenant else None

        # 获取角色详情（使用user_roles）
        result['role_info'] = user.user_roles.values('id', 'name', 'key')
        return DetailResponse(data=result, msg="获取成功")

    @action(methods=["PUT"], detail=False, permission_classes=[IsAuthenticated])
    def update_user_info(self, request):
        """修改当前用户信息"""
        serializer = UserInfoUpdateSerializer(request.user, data=request.data, request=request)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return DetailResponse(data=None, msg="修改成功")

    @action(methods=["PUT"], detail=False, permission_classes=[IsAuthenticated])
    def change_password(self, request):
        """密码修改"""
        data = request.data
        old_pwd = data.get("oldPassword")
        new_pwd = data.get("newPassword")
        new_pwd2 = data.get("newPassword2")

        if not all([old_pwd, new_pwd, new_pwd2]):
            return ErrorResponse(msg="参数不能为空")
        if new_pwd != new_pwd2:
            return ErrorResponse(msg="两次密码不匹配")

        user = request.user
        # 验证旧密码（支持明文或MD5）
        if check_password(old_pwd, user.password):
            is_valid = True
        else:
            old_pwd_md5 = hashlib.md5(old_pwd.encode(encoding="UTF-8")).hexdigest()
            is_valid = check_password(old_pwd_md5, user.password)

        if is_valid:
            user.set_password(new_pwd)  # 调用模型方法加密
            user.save()
            return DetailResponse(data=None, msg="修改成功")
        else:
            return ErrorResponse(msg="旧密码不正确")

    @action(methods=["PUT"], detail=True, permission_classes=[IsAuthenticated])
    def reset_to_default_password(self, request, pk):
        """恢复默认密码"""
        if not request.user.is_superuser:
            return ErrorResponse(msg="只允许超级管理员进行密码重置")
        
        user = Users.objects.filter(id=pk).first()
        if not user:
            return ErrorResponse(msg="未获取到用户")
        
        default_password = dispatch.get_system_config_values("base.default_password") or "admin123456"
        user.set_password(default_password)  # 调用模型方法加密
        user.save()
        return DetailResponse(data=None, msg="密码重置成功")

    @action(methods=["PUT"], detail=True, permission_classes=[IsAuthenticated])
    def reset_password(self, request, pk):
        """密码重置（管理员操作）"""
        if not request.user.is_superuser:
            return ErrorResponse(msg="只允许超级管理员进行密码重置")
        
        user = Users.objects.filter(id=pk).first()
        if not user:
            return ErrorResponse(msg="未获取到用户")
        
        data = request.data
        new_pwd = data.get("newPassword")
        new_pwd2 = data.get("newPassword2")
        
        if new_pwd != new_pwd2:
            return ErrorResponse(msg="两次密码不匹配")
        
        user.set_password(new_pwd)  # 调用模型方法加密
        user.save()
        return DetailResponse(data=None, msg="修改成功")

    def list(self, request, *args, **kwargs):
        """列表查询"""
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        
        if page is not None:
            serializer = self.get_serializer(page, many=True, request=request)
            return self.get_paginated_response(serializer.data)
        
        serializer = self.get_serializer(queryset, many=True, request=request)
        return SuccessResponse(data=serializer.data, msg="获取成功")