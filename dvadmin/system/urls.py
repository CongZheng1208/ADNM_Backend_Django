from rest_framework import routers
from django.urls import path, include  # 导入 include

from dvadmin.system.views.clause import PrivacyView, TermsServiceView
from dvadmin.system.views.login_log import LoginLogViewSet
from dvadmin.system.views.menu import MenuViewSet
from dvadmin.system.views.menu_button import MenuButtonViewSet
from dvadmin.system.views.operation_log import OperationLogViewSet
from dvadmin.system.views.role import RoleViewSet
from dvadmin.system.views.role_menu import RoleMenuPermissionViewSet
from dvadmin.system.views.role_menu_button_permission import RoleMenuButtonPermissionViewSet
from dvadmin.system.views.system_config import SystemConfigViewSet
from dvadmin.system.views.user import UserViewSet
from dvadmin.system.views.menu_field import MenuFieldViewSet

from dvadmin.system.views.xml_document import XmlDocumentViewSet
from dvadmin.system.views.xml_element import XmlElementViewSet
from dvadmin.system.views.functions import FunctionViewSet

from dvadmin.system.views.file_management import (  # 导入 4 个 API 类
    XMLSaveView,
    XMLReadView,
    DirectoryTreeView
)

# from dvadmin.system.views.project import ProjectViewSet

# myapp/urls.py
from django.urls import path



system_url = routers.SimpleRouter()
system_url.register(r'menu', MenuViewSet)
system_url.register(r'menu_button', MenuButtonViewSet)
system_url.register(r'role', RoleViewSet)
system_url.register(r'user', UserViewSet) 
system_url.register(r'operation_log', OperationLogViewSet)

system_url.register(r'system_config', SystemConfigViewSet)
system_url.register(r'role_menu_button_permission', RoleMenuButtonPermissionViewSet)
system_url.register(r'role_menu_permission', RoleMenuPermissionViewSet)
system_url.register(r'column', MenuFieldViewSet)
system_url.register(r'functions', FunctionViewSet)
system_url.register(r'xml_document', XmlDocumentViewSet)
system_url.register(r'xml_element', XmlElementViewSet)


# system_url.register(r'project', ProjectViewSet)

urlpatterns = [
    path("xml/save/", XMLSaveView.as_view(), name="xml-save"),
    # XML 读取：最终 URL 为 /api/system/xml/read/
    path("xml/read/", XMLReadView.as_view(), name="xml-read"),
    # 目录树：最终 URL 为 /api/system/directory/tree/（与前端请求匹配）
    path("directory/tree/", DirectoryTreeView.as_view(), name="directory-tree"),

    path('user/export/', UserViewSet.as_view({'post': 'export_data', })),
    path('user/import/', UserViewSet.as_view({'get': 'import_data', 'post': 'import_data'})),
    path('system_config/save_content/', SystemConfigViewSet.as_view({'put': 'save_content'})),
    path('system_config/get_association_table/', SystemConfigViewSet.as_view({'get': 'get_association_table'})),
    path('system_config/get_table_data/<int:pk>/', SystemConfigViewSet.as_view({'get': 'get_table_data'})),
    path('system_config/get_relation_info/', SystemConfigViewSet.as_view({'get': 'get_relation_info'})),
    path('login_log/', LoginLogViewSet.as_view({'get': 'list'})),
    path('login_log/<int:pk>/', LoginLogViewSet.as_view({'get': 'retrieve'})),
    path('clause/privacy.html', PrivacyView.as_view()),
    path('clause/terms_service.html', TermsServiceView.as_view())
]
urlpatterns += system_url.urls