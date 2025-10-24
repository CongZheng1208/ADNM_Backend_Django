import hashlib
import os

from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from application import dispatch
from dvadmin.utils.models import CoreModel, table_prefix, get_custom_app_models
from django.db import models
from django.contrib.auth.models import AbstractUser
import hashlib
from django.utils.translation import gettext_lazy as _


class CustomUserManager(UserManager):

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        user = super(CustomUserManager, self).create_superuser(username, email, password, **extra_fields)
        user.set_password(password)
        try:
            # user.user_roles.add(Role.objects.get(name="管理员"))
            user.save(using=self._db)
            return user
        except ObjectDoesNotExist:
            user.delete()
            raise ValidationError("角色`管理员`不存在, 创建失败, 请先执行python manage.py init")

class Users(CoreModel, AbstractUser):
    username = models.CharField(max_length=150, unique=True, db_index=True, verbose_name="用户账号", help_text="用户账号")
    # role = models.CharField(max_length=150, verbose_name="用户角色", help_text="用户角色")
    email = models.EmailField(max_length=255, verbose_name="邮箱", null=True, blank=True, help_text="邮箱")
    mobile = models.CharField(max_length=255, verbose_name="电话", null=True, blank=True, help_text="电话")
    avatar = models.CharField(max_length=255, verbose_name="头像", null=True, blank=True, help_text="头像")
    name = models.CharField(max_length=40, verbose_name="姓名", help_text="姓名")
    
    GENDER_CHOICES = ((0, "未知"), (1, "男"), (2, "女"))
    gender = models.IntegerField(choices=GENDER_CHOICES, default=0, verbose_name="性别", null=True, blank=True)
    
    USER_TYPE = ((0, "后台用户"), (1, "前台用户"))
    user_type = models.IntegerField(choices=USER_TYPE, default=0, verbose_name="用户类型", null=True, blank=True)
    
    login_error_count = models.IntegerField(default=0, verbose_name="登录错误次数")
    objects = CustomUserManager()  # 自定义用户管理器

    def set_password(self, raw_password):
        super().set_password(hashlib.md5(raw_password.encode()).hexdigest())

    class Meta:
        db_table = table_prefix + "system_users"
        verbose_name = "用户表"
        verbose_name_plural = verbose_name
        ordering = ("-create_datetime",)

class Role(CoreModel):
    name = models.CharField(max_length=64, verbose_name="角色名称", help_text="角色名称")
    key = models.CharField(max_length=64, unique=True, verbose_name="权限字符", help_text="权限字符")
    sort = models.IntegerField(default=1, verbose_name="角色顺序", help_text="角色顺序")
    status = models.BooleanField(default=True, verbose_name="角色状态", help_text="角色状态")

    # 与User的多对多（已有）
    role_users = models.ManyToManyField(  # 注意：原字段名是role，建议改为更清晰的role_users
        to="Users",
        blank=True,
        verbose_name="关联用户",
        related_name="user_roles",  # 反向查询：user.user_roles.all()
        help_text="关联角色"
    )

    class Meta:
        db_table = table_prefix + "system_role"
        verbose_name = "角色表"
        verbose_name_plural = verbose_name
        ordering = ("sort",)

# 角色-项目权限（新增）
class ProjectRolePermission(models.Model):
    PERMISSION_CHOICES = [('unavailable', '无权限'), ('read-only', '只读'), ('write', '可写'), ('admin', '管理员')]
    role = models.ForeignKey(
        'Role', on_delete=models.CASCADE, related_name='project_permissions', verbose_name="关联角色"
    )
    project = models.ForeignKey(
        'Project', on_delete=models.CASCADE, related_name='role_permissions', verbose_name="关联项目"
    )
    permission = models.CharField(max_length=20, choices=PERMISSION_CHOICES, default='unavailable')

    class Meta:
        db_table = table_prefix + "project_role_permission"
        verbose_name = "项目-角色权限表"
        unique_together = ("role", "project")  # 角色对项目的权限唯一

# 用户-项目权限（已有）
class ProjectUserPermission(models.Model):
    PERMISSION_CHOICES = [('unavailable', '无权限'), ('read-only', '只读'), ('write', '可写')]
    user = models.ForeignKey(
        'Users', on_delete=models.CASCADE, related_name='project_permissions', verbose_name="关联用户"
    )
    project = models.ForeignKey(
        'Project', on_delete=models.CASCADE, related_name='user_permissions', verbose_name="关联项目"
    )
    permission = models.CharField(max_length=20, choices=PERMISSION_CHOICES, default='unavailable')

    class Meta:
        db_table = table_prefix + "project_user_permission"
        verbose_name = "项目-用户权限表"
        unique_together = ("user", "project")
        
class Project(models.Model):
    name = models.CharField(max_length=255, null=True, blank=True, verbose_name="项目名称")
    details = models.CharField(max_length=255, null=True, blank=True, verbose_name="项目详情")
    base_name = models.CharField(max_length=255, null=True, blank=True, verbose_name="基础名称")
    last_updater = models.CharField(max_length=255, null=True, blank=True, verbose_name="最后更新人")
    last_updated = models.DateTimeField(auto_now=True, null=False, verbose_name="最后更新时间")
    owner = models.CharField(max_length=255, null=True, blank=True, verbose_name="所有者")
    source = models.CharField(max_length=255, null=True, blank=True, verbose_name="克隆来源")
    created = models.DateTimeField(auto_now_add=True, null=False, verbose_name="创建时间")
    status = models.CharField(max_length=255, null=True, blank=True, verbose_name="项目状态")
    LSAP_part_number = models.CharField(max_length=255, null=True, blank=True, verbose_name="LSAP部件号")
    aircraft_model_number = models.CharField(max_length=255, null=True, blank=True, verbose_name="飞机型号")

    class Meta:
        db_table = table_prefix + "project"
        verbose_name = "项目表"
        verbose_name_plural = verbose_name
        ordering = ("-created",)
        managed = True

class Menu(CoreModel):
    parent = models.ForeignKey(
        to="Menu",
        on_delete=models.CASCADE,
        verbose_name="上级菜单",
        null=True,
        blank=True,
        db_constraint=False,
        help_text="上级菜单",
    )
    icon = models.CharField(max_length=64, verbose_name="菜单图标", null=True, blank=True, help_text="菜单图标")
    name = models.CharField(max_length=64, verbose_name="菜单名称", help_text="菜单名称")
    sort = models.IntegerField(default=1, verbose_name="显示排序", null=True, blank=True, help_text="显示排序")
    ISLINK_CHOICES = (
        (0, "否"),
        (1, "是"),
    )
    is_link = models.BooleanField(default=False, verbose_name="是否外链", help_text="是否外链")
    link_url = models.CharField(max_length=255, verbose_name="链接地址", null=True, blank=True, help_text="链接地址")
    is_catalog = models.BooleanField(default=False, verbose_name="是否目录", help_text="是否目录")
    web_path = models.CharField(max_length=128, verbose_name="路由地址", null=True, blank=True, help_text="路由地址")
    component = models.CharField(max_length=128, verbose_name="组件地址", null=True, blank=True, help_text="组件地址")
    component_name = models.CharField(max_length=50, verbose_name="组件名称", null=True, blank=True,
                                      help_text="组件名称")
    status = models.BooleanField(default=True, blank=True, verbose_name="菜单状态", help_text="菜单状态")
    cache = models.BooleanField(default=False, blank=True, verbose_name="是否页面缓存", help_text="是否页面缓存")
    visible = models.BooleanField(default=True, blank=True, verbose_name="侧边栏中是否显示",
                                  help_text="侧边栏中是否显示")
    is_iframe = models.BooleanField(default=False, blank=True, verbose_name="框架外显示", help_text="框架外显示")
    is_affix = models.BooleanField(default=False, blank=True, verbose_name="是否固定", help_text="是否固定")

    @classmethod
    def get_all_parent(cls, id: int, all_list=None, nodes=None):
        """
        递归获取给定ID的所有层级
        :param id: 参数ID
        :param all_list: 所有列表
        :param nodes: 递归列表
        :return: nodes
        """
        if not all_list:
            all_list = Menu.objects.values("id", "name", "parent")
        if nodes is None:
            nodes = []
        for ele in all_list:
            if ele.get("id") == id:
                parent_id = ele.get("parent")
                if parent_id is not None:
                    cls.get_all_parent(parent_id, all_list, nodes)
                nodes.append(ele)
        return nodes
    class Meta:
        db_table = table_prefix + "system_menu"
        verbose_name = "菜单表"
        verbose_name_plural = verbose_name
        ordering = ("sort",)

class MenuField(CoreModel):
    model = models.CharField(max_length=64, verbose_name='表名')
    menu = models.ForeignKey(to='Menu', on_delete=models.CASCADE, verbose_name='菜单', db_constraint=False)
    field_name = models.CharField(max_length=64, verbose_name='模型表字段名')
    title = models.CharField(max_length=64, verbose_name='字段显示名')
    class Meta:
        db_table = table_prefix + "system_menu_field"
        verbose_name = "菜单字段表"
        verbose_name_plural = verbose_name
        ordering = ("id",)

class FieldPermission(CoreModel):
    role = models.ForeignKey(to='Role', on_delete=models.CASCADE, verbose_name='角色', db_constraint=False)
    field = models.ForeignKey(to='MenuField', on_delete=models.CASCADE,related_name='menu_field', verbose_name='字段', db_constraint=False)
    is_query = models.BooleanField(default=1, verbose_name='是否可查询')
    is_create = models.BooleanField(default=1, verbose_name='是否可创建')
    is_update = models.BooleanField(default=1, verbose_name='是否可更新')

    class Meta:
        db_table = table_prefix + "system_field_permission"
        verbose_name = "字段权限表"
        verbose_name_plural = verbose_name
        ordering = ("id",)

class MenuButton(CoreModel):
    menu = models.ForeignKey(
        to="Menu",
        db_constraint=False,
        related_name="menuPermission",
        on_delete=models.CASCADE,
        verbose_name="关联菜单",
        help_text="关联菜单",
    )
    name = models.CharField(max_length=64, verbose_name="名称", help_text="名称")
    value = models.CharField(unique=True, max_length=64, verbose_name="权限值", help_text="权限值")
    api = models.CharField(max_length=200, verbose_name="接口地址", help_text="接口地址")
    METHOD_CHOICES = (
        (0, "GET"),
        (1, "POST"),
        (2, "PUT"),
        (3, "DELETE"),
    )
    method = models.IntegerField(default=0, verbose_name="接口请求方法", null=True, blank=True,
                                 help_text="接口请求方法")

    class Meta:
        db_table = table_prefix + "system_menu_button"
        verbose_name = "菜单权限表"
        verbose_name_plural = verbose_name
        ordering = ("-name",)

class RoleMenuPermission(CoreModel):
    role = models.ForeignKey(
        to="Role",
        db_constraint=False,
        related_name="role_menu",
        on_delete=models.CASCADE,
        verbose_name="关联角色",
        help_text="关联角色",
    )
    menu = models.ForeignKey(
        to="Menu",
        db_constraint=False,
        related_name="role_menu",
        on_delete=models.CASCADE,
        verbose_name="关联菜单",
        help_text="关联菜单",
    )

    class Meta:
        db_table = table_prefix + "role_menu_permission"
        verbose_name = "角色菜单权限表"
        verbose_name_plural = verbose_name

class RoleMenuButtonPermission(CoreModel):
    role = models.ForeignKey(
        to="Role",
        db_constraint=False,
        related_name="role_menu_button",
        on_delete=models.CASCADE,
        verbose_name="关联角色",
        help_text="关联角色",
    )
    menu_button = models.ForeignKey(
        to="MenuButton",
        db_constraint=False,
        related_name="menu_button_permission",
        on_delete=models.CASCADE,
        verbose_name="关联菜单按钮",
        help_text="关联菜单按钮",
        null=True,
        blank=True
    )
    DATASCOPE_CHOICES = (
        (0, "仅本人数据权限"),
        (1, "本部门及以下数据权限"),
        (2, "本部门数据权限"),
        (3, "全部数据权限"),
        (4, "自定数据权限"),
    )
    data_range = models.IntegerField(default=0, choices=DATASCOPE_CHOICES, verbose_name="数据权限范围",
                                     help_text="数据权限范围")

    class Meta:
        db_table = table_prefix + "role_menu_button_permission"
        verbose_name = "角色按钮权限表"
        verbose_name_plural = verbose_name
        ordering = ("-create_datetime",)

class OperationLog(CoreModel):
    request_modular = models.CharField(max_length=64, verbose_name="请求模块", null=True, blank=True,
                                       help_text="请求模块")
    request_path = models.CharField(max_length=400, verbose_name="请求地址", null=True, blank=True,
                                    help_text="请求地址")
    request_body = models.TextField(verbose_name="请求参数", null=True, blank=True, help_text="请求参数")
    request_method = models.CharField(max_length=8, verbose_name="请求方式", null=True, blank=True,
                                      help_text="请求方式")
    request_msg = models.TextField(verbose_name="操作说明", null=True, blank=True, help_text="操作说明")
    request_ip = models.CharField(max_length=32, verbose_name="请求ip地址", null=True, blank=True,
                                  help_text="请求ip地址")
    request_browser = models.CharField(max_length=64, verbose_name="请求浏览器", null=True, blank=True,
                                       help_text="请求浏览器")
    response_code = models.CharField(max_length=32, verbose_name="响应状态码", null=True, blank=True,
                                     help_text="响应状态码")
    request_os = models.CharField(max_length=64, verbose_name="操作系统", null=True, blank=True, help_text="操作系统")
    json_result = models.TextField(verbose_name="返回信息", null=True, blank=True, help_text="返回信息")
    status = models.BooleanField(default=False, verbose_name="响应状态", help_text="响应状态")

    class Meta:
        db_table = table_prefix + "system_operation_log"
        verbose_name = "操作日志"
        verbose_name_plural = verbose_name
        ordering = ("-create_datetime",)

class SystemConfig(CoreModel):
    parent = models.ForeignKey(
        to="self",
        verbose_name="父级",
        on_delete=models.CASCADE,
        db_constraint=False,
        null=True,
        blank=True,
        help_text="父级",
    )
    title = models.CharField(max_length=50, verbose_name="标题", help_text="标题")
    key = models.CharField(max_length=100, verbose_name="键", help_text="键", db_index=True)
    value = models.JSONField(max_length=100, verbose_name="值", help_text="值", null=True, blank=True)
    sort = models.IntegerField(default=0, verbose_name="排序", help_text="排序", blank=True)
    status = models.BooleanField(default=True, verbose_name="启用状态", help_text="启用状态")
    data_options = models.JSONField(verbose_name="数据options", help_text="数据options", null=True, blank=True)
    FORM_ITEM_TYPE_LIST = (
        (0, "text"),
        (1, "datetime"),
        (2, "date"),
        (3, "textarea"),
        (4, "select"),
        (5, "checkbox"),
        (6, "radio"),
        (7, "img"),
        (8, "file"),
        (9, "switch"),
        (10, "number"),
        (11, "array"),
        (12, "imgs"),
        (13, "foreignkey"),
        (14, "manytomany"),
        (15, "time"),
    )
    form_item_type = models.IntegerField(
        choices=FORM_ITEM_TYPE_LIST, verbose_name="表单类型", help_text="表单类型", default=0, blank=True
    )
    rule = models.JSONField(null=True, blank=True, verbose_name="校验规则", help_text="校验规则")
    placeholder = models.CharField(max_length=50, null=True, blank=True, verbose_name="提示信息", help_text="提示信息")
    setting = models.JSONField(null=True, blank=True, verbose_name="配置", help_text="配置")

    class Meta:
        db_table = table_prefix + "system_config"
        verbose_name = "系统配置表"
        verbose_name_plural = verbose_name
        ordering = ("sort",)
        unique_together = (("key", "parent_id"),)

    def __str__(self):
        return f"{self.title}"

    def save(self, force_insert=False, force_update=False, using=None, update_fields=None):
        super().save(force_insert, force_update, using, update_fields)
        dispatch.refresh_system_config()  # 有更新则刷新系统配置

    def delete(self, using=None, keep_parents=False):
        res = super().delete(using, keep_parents)
        dispatch.refresh_system_config()
        return res

class LoginLog(CoreModel):
    LOGIN_TYPE_CHOICES = ((1, "普通登录"), (2, "微信扫码登录"),)
    username = models.CharField(max_length=32, verbose_name="登录用户名", null=True, blank=True, help_text="登录用户名")
    ip = models.CharField(max_length=32, verbose_name="登录ip", null=True, blank=True, help_text="登录ip")
    agent = models.TextField(verbose_name="agent信息", null=True, blank=True, help_text="agent信息")
    browser = models.CharField(max_length=200, verbose_name="浏览器名", null=True, blank=True, help_text="浏览器名")
    os = models.CharField(max_length=200, verbose_name="操作系统", null=True, blank=True, help_text="操作系统")
    continent = models.CharField(max_length=50, verbose_name="州", null=True, blank=True, help_text="州")
    country = models.CharField(max_length=50, verbose_name="国家", null=True, blank=True, help_text="国家")
    province = models.CharField(max_length=50, verbose_name="省份", null=True, blank=True, help_text="省份")
    city = models.CharField(max_length=50, verbose_name="城市", null=True, blank=True, help_text="城市")
    district = models.CharField(max_length=50, verbose_name="县区", null=True, blank=True, help_text="县区")
    isp = models.CharField(max_length=50, verbose_name="运营商", null=True, blank=True, help_text="运营商")
    area_code = models.CharField(max_length=50, verbose_name="区域代码", null=True, blank=True, help_text="区域代码")
    country_english = models.CharField(max_length=50, verbose_name="英文全称", null=True, blank=True,
                                       help_text="英文全称")
    country_code = models.CharField(max_length=50, verbose_name="简称", null=True, blank=True, help_text="简称")
    longitude = models.CharField(max_length=50, verbose_name="经度", null=True, blank=True, help_text="经度")
    latitude = models.CharField(max_length=50, verbose_name="纬度", null=True, blank=True, help_text="纬度")
    login_type = models.IntegerField(default=1, choices=LOGIN_TYPE_CHOICES, verbose_name="登录类型",
                                     help_text="登录类型")

    class Meta:
        db_table = table_prefix + "system_login_log"
        verbose_name = "登录日志"
        verbose_name_plural = verbose_name
        ordering = ("-create_datetime",)



class XmlElement(models.Model):
    """
    XML元素表：存储XML文档中的元素结构信息
    对应数据库表：xmlelement
    """
    # 主键字段（自增整数，非空，主键）
    ElementId = models.IntegerField(
        primary_key=True,
        default=0,
        verbose_name=_("元素ID"),
        help_text=_("XML元素的唯一标识，自增主键")
    )
    # 元素标签（非空，text类型）
    ElementTag = models.TextField(
        verbose_name=_("元素标签"),
        help_text=_("XML元素的标签名称，如<root>中的root"),
        blank=False,
        null=False
    )
    # 父元素ID（允许为空，整数类型）
    ParentElementId = models.IntegerField(
        null=True,
        blank=True,
        verbose_name=_("父元素ID"),
        help_text=_("指向父元素的ElementId，顶级元素为NULL")
    )
    # 同级索引（允许为空，整数类型）
    SiblingIndex = models.IntegerField(
        null=True,
        blank=True,
        verbose_name=_("同级索引"),
        help_text=_("在同级元素中的排序索引")
    )
    # 属性（非空，text类型，存储XML属性键值对）
    Attributes = models.TextField(
        verbose_name=_("属性"),
        help_text=_("XML元素的属性，通常以JSON格式存储键值对"),
        blank=False,
        null=False
    )
    # 子元素（允许为空，text类型）
    Children = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("子元素"),
        help_text=_("子元素ID列表，通常以逗号分隔或JSON数组存储")
    )
    # GUID（固定长度38，允许为空）
    Guid = models.CharField(
        max_length=38,
        null=True,
        blank=True,
        verbose_name=_("GUID"),
        help_text=_("元素的全局唯一标识符，长度38字符")
    )
    # 定义GUID（固定长度38，允许为空）
    GuidDef = models.CharField(
        max_length=38,
        null=True,
        blank=True,
        verbose_name=_("定义GUID"),
        help_text=_("元素定义的全局唯一标识符，长度38字符")
    )
    # 文档ID（外键关联XmlDocument）
    DocumentId = models.ForeignKey(
        'XmlDocument',
        on_delete=models.SET_NULL,  # 当关联的文档被删除时，设为NULL
        to_field='DocumentId',      # 关联XmlDocument的DocumentId字段
        db_column='DocumentId',     # 数据库中字段名保持不变
        null=True,
        blank=True,
        verbose_name=_("文档ID"),
        help_text=_("关联的XML文档ID")
    )
    # 源GUID（固定长度38，允许为空）
    SrcGuid = models.CharField(
        max_length=38,
        null=True,
        blank=True,
        verbose_name=_("源GUID"),
        help_text=_("源对象的全局唯一标识符，长度38字符")
    )
    # 目标GUID（固定长度38，允许为空）
    DestGuid = models.CharField(
        max_length=38,
        null=True,
        blank=True,
        verbose_name=_("目标GUID"),
        help_text=_("目标对象的全局唯一标识符，长度38字符")
    )
    # 名称（varchar类型，长度512，允许为空）
    Name = models.CharField(
        max_length=512,
        null=True,
        blank=True,
        verbose_name=_("名称"),
        help_text=_("元素的名称描述")
    )

    class Meta:
        db_table = table_prefix +"xmlelement"  # 映射数据库表名
        verbose_name = _("XML元素")
        verbose_name_plural = _("XML元素列表")
        ordering = ["ElementId"]  # 默认按ElementId升序排序

    def __str__(self):
        """对象字符串表示，用于Admin界面显示"""
        return f"{self.ElementTag} (ID: {self.ElementId})"

class XmlDocument(models.Model):
    """
    XML文档表：存储XML文档的基本信息和层级分类
    对应数据库表：xmldocument
    """
    # 主键字段（自增整数，非空，主键）
    DocumentId = models.IntegerField(
        primary_key=True,
        default=0,
        verbose_name=_("文档ID"),
        help_text=_("XML文档的唯一标识，自增主键")
    )
    # 文件路径（非空text类型）
    FilePath = models.TextField(
        null=False,
        blank=False,
        verbose_name=_("文件路径"),
        help_text=_("XML文档在系统中的存储路径")
    )
    # 文件名（非空text类型）
    FileName = models.TextField(
        null=False,
        blank=False,
        verbose_name=_("文件名"),
        help_text=_("XML文档的名称（包含扩展名）")
    )
    # 层级分类（Level1-Level4，允许为空）
    Level1 = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("一级分类"),
        help_text=_("XML文档的一级分类目录")
    )
    Level2 = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("二级分类"),
        help_text=_("XML文档的二级分类目录")
    )
    Level3 = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("三级分类"),
        help_text=_("XML文档的三级分类目录")
    )
    Level4 = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("四级分类"),
        help_text=_("XML文档的四级分类目录")
    )

    class Meta:
        # 映射数据库表名
        db_table = table_prefix +"xmldocument"
        # 中文显示名称
        verbose_name = _("XML文档")
        verbose_name_plural = _("XML文档列表")
        # 默认排序（按文档ID升序）
        ordering = ["DocumentId"]


    def __str__(self):
        """对象的字符串表示（用于Admin界面和调试）"""
        return f"{self.FilePath}/{self.FileName} (ID: {self.DocumentId})"

    @property
    def full_path(self):
        """返回完整文件路径（路径+文件名）"""
        return f"{self.FilePath}/{self.FileName}" if self.FilePath else self.FileName
    

class Functions(models.Model):
    """函数表：存储函数的基本信息"""
    Id = models.AutoField(
        primary_key=True,
        # default=0,
        verbose_name=_("函数ID"),
        help_text=_("函数的唯一标识，自增主键")
    )
    # 关键修改：添加 db_column，指定数据库表中实际的字段名
    FunctionName = models.CharField(
        max_length=512,
        null=False,
        blank=False,
        verbose_name=_("函数名称"),
        help_text=_("函数的名称"),
        db_column="function_name"  # 这里填写数据库表中实际的字段名（如 function_name）
    )
    Expression = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("表达式"),
        help_text=_("表达式全文"),
        db_column="expression"  # 其他字段同理，确保与数据库字段名一致
    )
    Description = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("函数描述"),
        help_text=_("函数的详细描述信息"),
        db_column="description"
    )
    DocumentId = models.ForeignKey(
        'XmlDocument',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        to_field='DocumentId',
        related_name='functions',
        verbose_name=_("文档ID"),
        help_text=_("关联的XML文档ID"),
        db_column="document_id"  # 外键字段对应数据库表的字段名（通常是 关联表主键名 + _id）
    )
    CreatedAt = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_("创建时间"),
        help_text=_("函数记录创建的时间"),
        db_column="created_at"
    )
    UpdatedAt = models.DateTimeField(
        auto_now=True,
        verbose_name=_("更新时间"),
        help_text=_("函数记录最后更新的时间"),
        db_column="updated_at"
    )

    class Meta:
        db_table = table_prefix + "functions"  # 确保表名正确（dvadmin_itnt_functions）
        verbose_name = _("函数")
        verbose_name_plural = _("函数列表")
        ordering = ["Id"]

    def __str__(self):
        return f"{self.FunctionName} (ID: {self.Id})"


class RpFunctions(models.Model):
    """
    RP与函数关系表：记录RP元素与函数的多对多关系
    对应数据库表：rp_functions
    """
    # 关系ID（自增主键）
    id = models.AutoField(
        primary_key=True,
        verbose_name=_("关系ID"),
        help_text=_("RP与函数关系的唯一标识")
    )
    # 关联的RP元素（外键关联到XmlElement）
    rp_id = models.ForeignKey(
        'XmlElement',
        on_delete=models.CASCADE,
        # to_field='ElementId',
        related_name='rp_functions',
        verbose_name=_("RP元素"),
        help_text=_("关联的RP类型元素"),
        db_column="rp_id"
    )
    # 关联的函数（外键关联到Functions）
    function_id = models.ForeignKey(
        'Functions',
        on_delete=models.CASCADE,
        # to_field='Id',
        related_name='rp_relations',
        verbose_name=_("函数"),
        help_text=_("关联的函数"),
        db_column="function_id"
    )
    # 关联说明（允许为空）
    relation_note = models.CharField(
        max_length=1024,
        null=True,
        blank=True,
        verbose_name=_("关联说明"),
        help_text=_("描述RP与函数之间的关系说明"),
        db_column="relation_note"
    )

    class Meta:
        db_table = table_prefix + "rp_functions"
        verbose_name = _("RP与函数关系")
        verbose_name_plural = _("RP与函数关系列表")
        # 确保一对RP和函数只能有一条关联记录
        unique_together = ('rp_id', 'function_id')
        ordering = ["id"]

    def __str__(self):
        return f"RP {self.rp_id.ElementId} - Function {self.function_id.Id}"


class DpFunctions(models.Model):
    """
    DP与函数关系表：记录DP元素与函数的多对多关系
    对应数据库表：dp_functions
    """
    # 关系ID（自增主键）
    id = models.AutoField(
        primary_key=True,
        verbose_name=_("关系ID"),
        help_text=_("DP与函数关系的唯一标识")
    )
    # 关联的DP元素（外键关联到XmlElement）
    dp_id = models.ForeignKey(
        'XmlElement',
        on_delete=models.CASCADE,
        # to_field='ElementId',
        related_name='dp_functions',
        verbose_name=_("DP元素"),
        help_text=_("关联的DP类型元素"),
        db_column="dp_id"
    )
    # 关联的函数（外键关联到Functions）
    function_id = models.ForeignKey(
        'Functions',
        on_delete=models.CASCADE,
        # to_field='Id',
        related_name='dp_relations',
        verbose_name=_("函数"),
        help_text=_("关联的函数"),
        db_column="function_id"
    )
    # 关联说明（允许为空）
    relation_note = models.CharField(
        max_length=1024,
        null=True,
        blank=True,
        verbose_name=_("关联说明"),
        help_text=_("描述DP与函数之间的关系说明"),
        db_column="relation_note"
    )

    class Meta:
        db_table = table_prefix + "dp_functions"
        verbose_name = _("DP与函数关系")
        verbose_name_plural = _("DP与函数关系列表")
        # 确保一对DP和函数只能有一条关联记录
        unique_together = ('dp_id', 'function_id')
        ordering = ["id"]

    def __str__(self):
        return f"DP {self.dp_id.ElementId} - Function {self.function_id.Id}"


class RpDocuments(models.Model):
    """
    RP与XML文档关系表：记录RP元素与XML文档的多对多关联关系
    对应数据库表：rp_documents（自动拼接table_prefix前缀）
    """
    # 关系ID：自增主键（唯一标识一条关联记录）
    id = models.AutoField(
        primary_key=True,
        verbose_name=_("关系ID"),
        help_text=_("RP元素与XML文档关联关系的唯一标识")
    )
    # 关联的RP元素：外键关联XmlElement（RP元素存储在XmlElement表中）
    rp_id = models.ForeignKey(
        'XmlElement',
        on_delete=models.CASCADE,  # 若关联的RP元素被删除，同步删除关联记录
        # to_field='ElementId',      # 关联XmlElement的主键字段ElementId
        related_name='rp_documents',  # 反向关联名：通过XmlElement查关联的文档关系
        verbose_name=_("RP元素"),
        help_text=_("关联的RP类型XML元素（取自XmlElement表）"),
        db_column="rp_id"  # 数据库表中实际字段名（与外键关联字段名保持一致）
    )
    # 关联的XML文档：外键关联XmlDocument
    document_id = models.ForeignKey(
        'XmlDocument',
        on_delete=models.CASCADE,  # 若关联的文档被删除，同步删除关联记录
        # to_field='DocumentId',     # 关联XmlDocument的主键字段DocumentId
        related_name='rp_relations',  # 反向关联名：通过XmlDocument查关联的RP元素关系
        verbose_name=_("XML文档"),
        help_text=_("关联的XML文档（取自XmlDocument表）"),
        db_column="document_id"  # 数据库表中实际字段名
    )
    # 关联说明：可选字段，描述该RP元素与文档的关联场景/用途
    relation_note = models.CharField(
        max_length=1024,
        null=True,
        blank=True,
        verbose_name=_("关联说明"),
        help_text=_("描述RP元素与XML文档的关联场景（如：该RP为文档的核心配置元素）"),
        db_column="relation_note"
    )

    class Meta:
        # 数据库表名：拼接前缀（如原表prefix为"dvadmin_itnt_"，则表名为"dvadmin_itnt_rp_documents"）
        db_table = table_prefix + "rp_documents"
        verbose_name = _("RP与XML文档关系")
        verbose_name_plural = _("RP与XML文档关系列表")
        # 唯一约束：避免同一RP元素与同一文档重复建立关联
        unique_together = ('rp_id', 'document_id')
        # 默认排序：按关系ID升序（便于按创建顺序查看）
        ordering = ["id"]

    def __str__(self):
        """对象字符串表示（Admin界面/调试时显示）"""
        return f"RP {self.rp_id.ElementId} - Document {self.document_id.DocumentId} ({self.document_id.FileName})"
    



class DpDocuments(models.Model):
    """
    DP与XML文档关系表：记录DP元素与XML文档的多对多关联关系
    对应数据库表：dp_documents（自动拼接table_prefix前缀）
    """
    # 关系ID：自增主键（唯一标识一条关联记录）
    id = models.AutoField(
        primary_key=True,
        verbose_name=_("关系ID"),
        help_text=_("DP元素与XML文档关联关系的唯一标识")
    )
    # 关联的DP元素：外键关联XmlElement（DP元素存储在XmlElement表中）
    dp_id = models.ForeignKey(
        'XmlElement',
        on_delete=models.CASCADE,  # 若关联的DP元素被删除，同步删除关联记录
        # to_field='ElementId',      # 关联XmlElement的主键字段ElementId
        related_name='dp_documents',  # 反向关联名：通过XmlElement查关联的文档关系
        verbose_name=_("DP元素"),
        help_text=_("关联的DP类型XML元素（取自XmlElement表）"),
        db_column="dp_id"  # 数据库表中实际字段名
    )
    # 关联的XML文档：外键关联XmlDocument
    document_id = models.ForeignKey(
        'XmlDocument',
        on_delete=models.CASCADE,  # 若关联的文档被删除，同步删除关联记录
        # to_field='DocumentId',     # 关联XmlDocument的主键字段DocumentId
        related_name='dp_relations',  # 反向关联名：通过XmlDocument查关联的DP元素关系
        verbose_name=_("XML文档"),
        help_text=_("关联的XML文档（取自XmlDocument表）"),
        db_column="document_id"  # 数据库表中实际字段名
    )
    # 关联说明：可选字段，描述该DP元素与文档的关联场景/用途
    relation_note = models.CharField(
        max_length=1024,
        null=True,
        blank=True,
        verbose_name=_("关联说明"),
        help_text=_("描述DP元素与XML文档的关联场景（如：该DP为文档的实时数据元素）"),
        db_column="relation_note"
    )

    class Meta:
        # 数据库表名：拼接前缀（与RpDocuments保持命名一致性）
        db_table = table_prefix + "dp_documents"
        verbose_name = _("DP与XML文档关系")
        verbose_name_plural = _("DP与XML文档关系列表")
        # 唯一约束：避免同一DP元素与同一文档重复建立关联
        unique_together = ('dp_id', 'document_id')
        # 默认排序：按关系ID升序
        ordering = ["id"]

    def __str__(self):
        """对象字符串表示（Admin界面/调试时显示）"""
        return f"DP {self.dp_id.ElementId} - Document {self.document_id.DocumentId} ({self.document_id.FileName})"


