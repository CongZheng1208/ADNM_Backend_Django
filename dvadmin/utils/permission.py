# -*- coding: utf-8 -*-

"""
@author:  CongZheng
 
@Created on: 2021/6/6 006 10:30
@Remark: 自定义权限
"""
import re
import logging

from django.contrib.auth.models import AnonymousUser
from django.db.models import F
from rest_framework.permissions import BasePermission
from dvadmin.system.models import RoleMenuButtonPermission, ProjectRolePermission
from rest_framework import permissions


logger = logging.getLogger(__name__)



def ValidationApi(reqApi, validApi):
    """
    验证当前用户是否有接口权限
    :param reqApi: 当前请求的接口
    :param validApi: 用于验证的接口
    :return: True或者False
    """
    if validApi is not None:
        valid_api = validApi.replace('{id}', '.*?')
        matchObj = re.match(valid_api, reqApi, re.M | re.I)
        if matchObj:
            return True
        else:
            return False
    else:
        return False


class AnonymousUserPermission(BasePermission):
    """
    匿名用户权限
    """

    def has_permission(self, request, view):
        if isinstance(request.user, AnonymousUser):
            return False
        return True


def ReUUID(api):
    """
    将接口的uuid替换掉
    :param api:
    :return:
    """
    pattern = re.compile(r'[a-f\d]{4}(?:[a-f\d]{4}-){4}[a-f\d]{12}/$')
    m = pattern.search(api)
    if m:
        res = api.replace(m.group(0), ".*/")
        return res
    else:
        return None



class CustomPermission(permissions.BasePermission):
    """
    自定义权限类：
    1. 无project属性：直接通过
    2. 有project属性：按项目-角色权限判断
    """
    # 权限对应的允许方法（优先级：admin > write > read-only）
    PERMISSION_METHODS = {
        'admin': ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS', 'PATCH'],
        'write': ['GET', 'POST', 'PUT', 'DELETE'],
        'read-only': ['GET']
    }
    # 权限优先级（用于取最高权限）
    PERMISSION_PRIORITY = {'read-only': 1, 'write': 2, 'admin': 3}

    def has_permission(self, request, view):
        # 匿名用户直接拒绝
        if isinstance(request.user, AnonymousUser):
            logger.info(f"request.user is：{request.user}")
            return False
        
        # 超级管理员直接通过
        if request.user.is_superuser:
            logger.info("超级管理员，权限全开")
            return True
        
        # 第一步：检查request是否有project属性，无则直接返回True
        project_id = request.query_params.get('project_id')  # 从URL参数中提取
        # 如果没有project_id参数，直接返回True
        if not project_id:
            logger.info(f"未传入project_id参数，直接通过")
            return True
        
        # 第二步：有project属性，处理项目权限逻辑
        try:
            # 获取用户角色ID列表
            role_id_list = request.user.user_roles.values_list('id', flat=True)
            if not role_id_list:  # 无角色，拒绝
                return False
            
            logger.info(f"role_id_list is：{role_id_list}")
            logger.info(f"project_id is：{project_id}")

            # 查询该项目与用户角色的关联权限
            project_permissions = ProjectRolePermission.objects.filter(
                project=project_id,
                role_id__in=role_id_list  # 角色在用户拥有的角色中
            ).values_list('permission', flat=True)  # 只取permission字段
            
            if not project_permissions:  # 无关联权限，拒绝
                return False
            
            # 确定最高权限（按优先级排序取最后一个）
            sorted_permissions = sorted(
                project_permissions,
                key=lambda p: self.PERMISSION_PRIORITY.get(p, 0)
            )
            highest_permission = sorted_permissions[-1]  # 最高权限
            current_method = request.method
            
            # 判断当前方法是否在最高权限允许的范围内
            allowed_methods = self.PERMISSION_METHODS.get(highest_permission, [])

            logger.info(f"当前方法是 is：{current_method}")
            logger.info(f"允许方法是 is：{allowed_methods}")

            logger.info(f"最终结果是 is：{current_method in allowed_methods}")
            return current_method in allowed_methods
        
        except Exception as e:
            logger.error(f"权限检查异常: {str(e)}")
            return False