# -*- coding: utf-8 -*-

"""
@author:  CongZheng
 
@Created on: 2021/6/3 003 0:30
@Remark: 角色管理
"""
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from dvadmin.system.models import Role, Menu, MenuButton
from dvadmin.system.views.menu import MenuSerializer
from dvadmin.system.views.menu_button import MenuButtonSerializer
from dvadmin.utils.crud_mixin import FastCrudMixin
from dvadmin.utils.field_permission import FieldPermissionMixin
from dvadmin.utils.json_response import SuccessResponse, DetailResponse
from dvadmin.utils.serializers import CustomModelSerializer
from dvadmin.utils.validator import CustomUniqueValidator
from dvadmin.utils.viewset import CustomModelViewSet


class RoleSerializer(CustomModelSerializer):
    """
    角色-序列化器
    """

    class Meta:
        model = Role
        fields = "__all__"
        read_only_fields = ["id"]


class RoleCreateUpdateSerializer(CustomModelSerializer):
    """角色管理 创建/更新时的序列化器"""
    menu = MenuSerializer(many=True, read_only=True)
    permission = MenuButtonSerializer(many=True, read_only=True)
    key = serializers.CharField(
        max_length=50,
        validators=[CustomUniqueValidator(queryset=Role.objects.all(), message="权限字符必须唯一")]
    )
    name = serializers.CharField(
        max_length=50, 
        validators=[CustomUniqueValidator(queryset=Role.objects.all())]
    )

    def validate(self, attrs: dict):
        return super().validate(attrs)

    def create(self, validated_data):
        # 1. 创建角色
        role = Role.objects.create(**validated_data)
        
        # 2. 定义需要自动关联的menu_id列表
        default_menu_ids = [1, 2, 4, 5, 6, 7, 8, 10, 11, 13, 14, 15, 16, 19, 101, 102, 103, 104, 105]
        
        # 3. 查询这些menu_id对应的菜单对象（过滤存在的菜单，避免报错）
        menus = Menu.objects.filter(id__in=default_menu_ids)
        
        # 4. 通过关联模型RoleMenuPermission批量创建关联记录
        # 注意：替换为你的实际关联模型名（如RoleMenuPermission）
        from dvadmin.system.models import RoleMenuPermission  # 导入你的关联模型
        
        # 批量创建数据列表
        role_menu_list = [
            RoleMenuPermission(role=role, menu=menu)
            for menu in menus
        ]
        
        # 批量插入数据库（效率更高）
        RoleMenuPermission.objects.bulk_create(role_menu_list)
        
        return role

    class Meta:
        model = Role
        fields = '__all__'

class MenuPermissionSerializer(CustomModelSerializer):
    """
    菜单的按钮权限
    """
    menuPermission = serializers.SerializerMethodField()

    def get_menuPermission(self, instance):
        is_superuser = self.request.user.is_superuser
        if is_superuser:
            queryset = MenuButton.objects.filter(menu__id=instance.id)
        else:
            menu_permission_id_list = self.request.user.user_roles.values_list('permission', flat=True)
            queryset = MenuButton.objects.filter(id__in=menu_permission_id_list, menu__id=instance.id)
        serializer = MenuButtonSerializer(queryset, many=True, read_only=True)
        return serializer.data

    class Meta:
        model = Menu
        fields = ['id', 'parent', 'name', 'menuPermission']


class MenuButtonPermissionSerializer(CustomModelSerializer):
    """
    菜单和按钮权限
    """
    isCheck = serializers.SerializerMethodField()

    def get_isCheck(self, instance):
        is_superuser = self.request.user.is_superuser
        if is_superuser:
            return True
        else:
            return MenuButton.objects.filter(
                menu__id=instance.id,
                role__id__in=self.request.user.user_roles.values_list('id', flat=True),
            ).exists()

    class Meta:
        model = Menu
        fields = '__all__'


class RoleViewSet(CustomModelViewSet, FastCrudMixin, FieldPermissionMixin):
    """
    角色管理接口
    list:查询
    create:新增
    update:修改
    retrieve:单例
    destroy:删除
    """
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    create_serializer_class = RoleCreateUpdateSerializer
    update_serializer_class = RoleCreateUpdateSerializer
    search_fields = ['name', 'key']
    