# 函数管理（Functions）接口文档

## 一、公共说明

1. **基础 URL**：所有接口基于前缀 `${apiRoot}api/system/functions`（`apiRoot` 为项目部署根路径，需结合实际环境配置）
2. **响应格式**：统一 JSON 格式，成功响应返回 `code=2000`、`msg`（提示信息）、`data`（业务数据）；错误响应返回 `code≠2000`、`msg`（错误信息）
3. **分页规则**：列表查询接口默认支持分页，参数 `page`（默认 1）、`page_size`（默认 10），分页响应包含 `count`（总条数）、`next`（下一页 URL）、`previous`（上一页 URL）、`results`（当前页数据）
4. **请求方法**：遵循 RESTful 规范，GET（查询）、POST（创建）、PUT/PATCH（更新）、DELETE（删除）

## 二、核心接口列表

### 1. 函数基础操作接口

#### 1.1 获取函数列表

- **接口路径**：`/`
- **请求方法**：GET
- **功能描述**：获取函数列表，支持按文档 ID、函数名称过滤，及关键词搜索、排序
- **请求参数（Query）**：
  | 参数名 | 类型 | 必选 | 说明 | 示例 |
  |--------|------|------|------|------|
  | `DocumentId` | 整数 | 否 | 按关联文档 ID 过滤 | 1 |
  | `FunctionName` | 字符串 | 否 | 按函数名称精确过滤 | "temp_calc" |
  | `search` | 字符串 | 否 | 关键词搜索（匹配函数名、描述、表达式） | "温度计算" |
  | `ordering` | 字符串 | 否 | 排序字段（`Id`/`FunctionName`/`CreatedAt`，前缀`-`表示降序） | "-CreatedAt" |
  | `page` | 整数 | 否 | 页码 | 1 |
  | `page_size` | 整数 | 否 | 每页条数 | 20 |
- **成功响应（2000）**：
  ```json
  {
    "code": 2000,
    "msg": "函数列表获取成功",
    "data": {
      "count": 50,
      "next": "${apiRoot}api/system/functions/?page=2&page_size=20",
      "previous": null,
      "results": [
        {
          "Id": 1,
          "FunctionName": "temp_calc",
          "Description": "温度转换计算函数",
          "Expression": "C = (F - 32) * 5/9",
          "DocumentId": {
            "DocumentId": 1,
            "FileName": "sensor_config.xml",
            "full_path": "/config/sensor_config.xml"
          },
          "CreatedAt": "2025-01-01T10:00:00Z",
          "UpdatedAt": "2025-01-02T14:30:00Z"
        }
      ]
    }
  }
  ```

#### 1.2 获取函数详情

- **接口路径**：`/{id}/`（`id` 为函数 ID）
- **请求方法**：GET
- **功能描述**：获取单个函数的完整信息（含关联文档详情）
- **成功响应（2000）**：
  ```json
  {
    "code": 2000,
    "msg": "函数详情获取成功",
    "data": {
      "Id": 1,
      "FunctionName": "temp_calc",
      "Description": "温度转换计算函数",
      "Expression": "C = (F - 32) * 5/9",
      "DocumentId": {
        "DocumentId": 1,
        "FileName": "sensor_config.xml",
        "full_path": "/config/sensor_config.xml"
      },
      "CreatedAt": "2025-01-01T10:00:00Z",
      "UpdatedAt": "2025-01-02T14:30:00Z"
    }
  }
  ```

#### 1.3 创建函数

- **接口路径**：`/`
- **请求方法**：POST
- **功能描述**：创建新函数，支持关联文档
- **请求参数（Body）**：
  | 参数名 | 类型 | 必选 | 说明 | 示例 |
  |--------|------|------|------|------|
  | `FunctionName` | 字符串 | 是 | 函数名称（唯一） | "pressure_calc" |
  | `Description` | 字符串 | 否 | 函数描述 | "压力单位转换函数" |
  | `Expression` | 字符串 | 否 | 函数表达式 | "kPa = psi \* 6.895" |
  | `document_id` | 整数 | 否 | 关联文档 ID（需存在对应 XmlDocument） | 2 |
- **成功响应（2000）**：
  ```json
  {
    "code": 2000,
    "msg": "函数创建成功",
    "data": {
      "Id": 2,
      "FunctionName": "pressure_calc",
      "Description": "压力单位转换函数",
      "Expression": "kPa = psi * 6.895",
      "DocumentId": 2,
      "CreatedAt": "2025-01-03T09:15:00Z",
      "UpdatedAt": "2025-01-03T09:15:00Z"
    }
  }
  ```

#### 1.4 全量更新函数

- **接口路径**：`/{id}/`（`id` 为函数 ID）
- **请求方法**：PUT
- **功能描述**：全量更新函数信息（需传入所有必填字段）
- **请求参数（Body）**：同“创建函数”（`Id`/`CreatedAt`/`UpdatedAt` 为只读字段，无需传入）
- **成功响应（2000）**：同“创建函数”响应格式

#### 1.5 部分更新函数

- **接口路径**：`/{id}/`（`id` 为函数 ID）
- **请求方法**：PATCH
- **功能描述**：部分更新函数信息（仅需传入需修改的字段）
- **请求参数（Body）**：
  | 参数名 | 类型 | 必选 | 说明 | 示例 |
  |--------|------|------|------|------|
  | `Description` | 字符串 | 否 | 仅修改函数描述 | "高精度压力单位转换函数" |
  | `Expression` | 字符串 | 否 | 仅修改函数表达式 | "kPa = psi \* 6.8948" |
- **成功响应（2000）**：同“创建函数”响应格式

#### 1.6 删除函数

- **接口路径**：`/{id}/`（`id` 为函数 ID）
- **请求方法**：DELETE
- **功能描述**：删除指定函数（关联的 RP/DP 关系会自动保留，需手动删除）
- **成功响应（2000）**：
  ```json
  {
    "code": 2000,
    "msg": "函数删除成功",
    "data": null
  }
  ```

### 2. 函数与 RP/DP 关联操作接口

#### 2.1 获取函数关联的 RP 元素

- **接口路径**：`/{id}/related_rps/`（`id` 为函数 ID）
- **请求方法**：GET
- **功能描述**：获取指定函数已关联的所有 RP 元素（XmlElement）
- **成功响应（2000）**：
  ```json
  {
    "code": 2000,
    "msg": "函数关联RP元素获取成功",
    "data": [
      {
        "id": 1,
        "rp_id": {
          "ElementId": 101,
          "ElementTag": "RP_Temp",
          "Name": "温度RP元素",
          "Guid": "rp_guid_101"
        },
        "function_id": {
          "Id": 1,
          "FunctionName": "temp_calc",
          "Description": "温度转换计算函数",
          "Expression": "C = (F - 32) * 5/9",
          "CreatedAt": "2025-01-01T10:00:00Z",
          "UpdatedAt": "2025-01-02T14:30:00Z"
        },
        "relation_note": "温度计算关联"
      }
    ]
  }
  ```

#### 2.2 获取函数关联的 DP 元素

- **接口路径**：`/{id}/related_dps/`（`id` 为函数 ID）
- **请求方法**：GET
- **功能描述**：获取指定函数已关联的所有 DP 元素（XmlElement）
- **成功响应（2000）**：格式同“获取函数关联的 RP 元素”，`rp_id` 替换为 `dp_id`

#### 2.3 单个添加 RP 关联

- **接口路径**：`/{id}/add_rp_relation/`（`id` 为函数 ID）
- **请求方法**：POST
- **功能描述**：为函数添加单个 RP 元素关联
- **请求参数（Body）**：
  | 参数名 | 类型 | 必选 | 说明 | 示例 |
  |--------|------|------|------|------|
  | `rp_id` | 整数 | 是 | RP 元素 ID（需存在对应 XmlElement） | 102 |
  | `relation_note` | 字符串 | 否 | 关联说明 | "备用温度 RP 关联" |
- **成功响应（2000）**：
  ```json
  {
    "code": 2000,
    "msg": "RP关联添加成功",
    "data": {
      "id": 2,
      "rp_id": {
        "ElementId": 102,
        "ElementTag": "RP_Temp_Bak",
        "Name": "备用温度RP元素",
        "Guid": "rp_guid_102"
      },
      "function_id": {
        "Id": 1,
        "FunctionName": "temp_calc"
      },
      "relation_note": "备用温度RP关联"
    }
  }
  ```
- **错误响应（400）**：若 RP 元素不存在或关联已存在
  ```json
  {
    "code": 400,
    "msg": "RP element with id 102 does not exist",
    "data": null
  }
  ```

#### 2.4 单个添加 DP 关联

- **接口路径**：`/{id}/add_dp_relation/`（`id` 为函数 ID）
- **请求方法**：POST
- **功能描述**：为函数添加单个 DP 元素关联
- **请求参数（Body）**：同“单个添加 RP 关联”，`rp_id` 替换为 `dp_id`
- **成功/错误响应**：格式同“单个添加 RP 关联”

#### 2.5 单个删除 RP 关联

- **接口路径**：`/{id}/remove_rp_relation/`（`id` 为函数 ID）
- **请求方法**：DELETE
- **功能描述**：删除函数与单个 RP 元素的关联
- **请求参数（Body）**：
  | 参数名 | 类型 | 必选 | 说明 | 示例 |
  |--------|------|------|------|------|
  | `rp_id` | 整数 | 是 | 需删除关联的 RP 元素 ID | 102 |
- **成功响应（2000）**：
  ```json
  {
    "code": 2000,
    "msg": "RP关联移除成功",
    "data": null
  }
  ```

#### 2.6 单个删除 DP 关联

- **接口路径**：`/{id}/remove_dp_relation/`（`id` 为函数 ID）
- **请求方法**：DELETE
- **功能描述**：删除函数与单个 DP 元素的关联
- **请求参数（Body）**：同“单个删除 RP 关联”，`rp_id` 替换为 `dp_id`
- **成功响应**：格式同“单个删除 RP 关联”

### 3. 函数与 RP/DP 批量关联操作接口

#### 3.1 批量添加 RP 关联

- **接口路径**：`/{id}/batch_add_rp_relations/`（`id` 为函数 ID）
- **请求方法**：POST
- **功能描述**：为函数批量添加多个 RP 元素关联，支持跳过已存在的关联、返回错误详情
- **请求参数（Body）**：
  | 参数名 | 类型 | 必选 | 说明 | 示例 |
  |--------|------|------|------|------|
  | `relations` | 数组 | 是 | 批量关联列表，每个元素含`rp_id`和可选`relation_note` | 见下方示例 |
- **请求参数示例**：
  ```json
  {
    "relations": [
      { "rp_id": 103, "relation_note": "第三路温度RP" },
      { "rp_id": 104 }, // 无关联说明
      { "rp_id": 105, "relation_note": "第五路温度RP" }
    ]
  }
  ```
- **成功响应（2000）**：返回处理统计及错误详情
  ```json
  {
    "code": 2000,
    "msg": "批量添加完成，成功2个，跳过1个",
    "data": {
      "created": 2, // 新增成功数量
      "skipped": 1, // 跳过数量（如关联已存在）
      "total": 3, // 总提交数量
      "errors": [
        "RP关联已存在: RP ID 104" // 跳过/错误原因
      ]
    }
  }
  ```

#### 3.2 批量添加 DP 关联

- **接口路径**：`/{id}/batch_add_dp_relations/`（`id` 为函数 ID）
- **请求方法**：POST
- **功能描述**：为函数批量添加多个 DP 元素关联
- **请求参数（Body）**：同“批量添加 RP 关联”，`rp_id` 替换为 `dp_id`
- **成功响应**：格式同“批量添加 RP 关联”

#### 3.3 批量删除 RP 关联

- **接口路径**：`/{id}/batch_remove_rp_relations/`（`id` 为函数 ID）
- **请求方法**：DELETE
- **功能描述**：批量删除函数与多个 RP 元素的关联，支持跳过不存在的关联
- **请求参数（Body）**：
  | 参数名 | 类型 | 必选 | 说明 | 示例 |
  |--------|------|------|------|------|
  | `rp_ids` | 数组 | 是 | 需删除关联的 RP 元素 ID 列表 | [103, 104, 106] |
- **成功响应（2000）**：
  ```json
  {
    "code": 2000,
    "msg": "批量删除完成，成功删除2个，未找到1个",
    "data": {
      "deleted": 2, // 删除成功数量
      "not_found": 1, // 未找到关联的数量
      "total": 3 // 总提交数量
    }
  }
  ```

#### 3.4 批量删除 DP 关联

- **接口路径**：`/{id}/batch_remove_dp_relations/`（`id` 为函数 ID）
- **请求方法**：DELETE
- **功能描述**：批量删除函数与多个 DP 元素的关联
- **请求参数（Body）**：同“批量删除 RP 关联”，`rp_ids` 替换为 `dp_ids`
- **成功响应**：格式同“批量删除 RP 关联”

## 三、常见错误码说明

| 错误码 | 说明       | 场景示例                                             |
| ------ | ---------- | ---------------------------------------------------- |
| 400    | 参数错误   | 缺少必填字段、参数格式非法、关联已存在               |
| 404    | 资源不存在 | 函数 ID 不存在、RP/DP 元素 ID 不存在、关联关系不存在 |
| 500    | 服务器错误 | 数据库异常、内部逻辑错误                             |

# ATA 相关数据接口文档

本文档描述 `FunctionViewSet` 中与 ATA 相关的两个核心接口：`GET /get_ATA_related_data_sql`（查询）和 `POST /post_ATA_related_data_sql`（维护），包含接口功能、请求参数、响应格式、示例等关键信息。

## 一、通用说明

- **基础路径**：所有接口基于项目路由前缀，完整路径格式为 `{项目域名}/api/system/functions/{接口名}/`（注意末尾斜杠）。
- **响应格式**：统一使用 JSON 格式，包含 `code`（状态码）、`msg`（提示信息）、`data`（业务数据）三个核心字段：
  - 成功响应：`code=2000`，`data` 为业务数据；
  - 失败响应：`code≠2000`，`msg` 为错误原因，`data=null`。
- **数据关联**：接口围绕 `Level2`（ATA 二级分类）展开，关联 `XmlDocument`（XML 文档）、`Functions`（函数）、`XmlElement`（XML 元素）及各类关系表（`RpDocuments`/`DpDocuments`/`RpFunctions`/`DpFunctions`）。

## 二、GET 接口：查询 ATA 相关数据

### 1. 接口信息

- **接口路径**：`/api/system/functions/get_ATA_related_data_sql/`
- **请求方法**：`GET`
- **功能描述**：根据 `Level2`（ATA 二级分类）查询关联的 XML 文档、函数、RP/DP 元素，以及基于 RP 计算的 `DPremote`（远程 DP 元素）。

### 2. 请求参数

仅支持 **URL 查询参数**，必填参数 1 个，无可选参数。

| 参数名 | 类型   | 是否必填 | 说明                           | 示例值       |
| ------ | ------ | -------- | ------------------------------ | ------------ |
| level2 | String | 是       | ATA 二级分类名称，用于筛选文档 | "ATA 27 HLS" |

### 3. 响应格式

#### 3.1 成功响应（code=2000）

```json
{
  "code": 2000,
  "msg": "查询成功，共找到2个文档",
  "data": {
    "Name": "ATA 27 HLS", // 传入的 Level2 值
    "Children": [
      // 关联的 XML 文档列表，每个元素为一个文档对象
      {
        "documentID": 96, // 文档ID（XmlDocument.DocumentId）
        "Name": "HF_FSECUCLASS.xml", // 文档文件名（XmlDocument.FileName）
        "DP": [
          // 文档关联的 DP 元素（来自 RpDocuments 表）
          {
            "ElementId": 201, // 元素ID（XmlElement.ElementId）
            "ElementTag": "A429Port", // 元素标签（XmlElement.ElementTag）
            "Name": "pi429_A1_052", // 元素名称（XmlElement.Name）
            "Guid": "a84afaabb-3d51-4522-a3a4-e318881a119ea", // 元素全局唯一标识
            "ParentElementId": 80, // 父元素ID（XmlElement.ParentElementId）
            "Attributes": "{\"Name\": \"pi429_A1_052\", \"Direction\": \"Destination\"}", // 元素属性（JSON字符串）
            "DocumentId": 7 // 元素所属文档ID（XmlElement.DocumentId）
          }
        ],
        "RP": [
          // 文档关联的 RP 元素（来自 RpDocuments 表）
          {
            "ElementId": 101,
            "ElementTag": "A429Port",
            "Name": "pi429_A1_234_2",
            "Guid": "ada8ae160-2b91-4035-b94b-858853a7d853a",
            "ParentElementId": 80,
            "Attributes": "{\"Name\": \"pi429_A1_234_2\", \"Direction\": \"Destination\"}",
            "DocumentId": 7
          }
        ],
        "DPremote": [
          // 文档级 DPremote（基于 RP 关联计算，SQL 逻辑）
          {
            "ElementId": 14242,
            "ElementTag": "DP",
            "Name": "Status",
            "Guid": "ad7834c2d-31e6-4814-b2ab-7fac95b972aba",
            "ParentElementId": 14241,
            "Attributes": "{\"Name\": \"Status\", \"NameDef\": \"HF_RFANCLASS.DISC_Fault.Status\"}",
            "DocumentId": 32
          }
        ],
        "Functions": [
          // 文档关联的函数列表（含函数级 DPremote）
          {
            "FunctionID": 2, // 函数ID（Functions.Id）
            "Expression": "a+b=2", // 函数表达式（Functions.Expression）
            "FunctionName": "function2", // 函数名称（Functions.FunctionName）
            "DP": [
              // 函数关联的 DP 元素（来自 DpFunctions 表）
              {
                "ElementId": 201,
                "ElementTag": "A429Port",
                "Name": "pi429_A1_052",
                "Guid": "a84afaabb-3d51-4522-a3a4-e318881a119ea",
                "ParentElementId": 80,
                "Attributes": "{\"Name\": \"pi429_A1_052\", \"Direction\": \"Destination\"}",
                "DocumentId": 7
              }
            ],
            "RP": [
              // 函数关联的 RP 元素（来自 RpFunctions 表）
              {
                "ElementId": 101,
                "ElementTag": "A429Port",
                "Name": "pi429_A1_234_2",
                "Guid": "ada8ae160-2b91-4035-b94b-858853a7d853a",
                "ParentElementId": 80,
                "Attributes": "{\"Name\": \"pi429_A1_234_2\", \"Direction\": \"Destination\"}",
                "DocumentId": 7
              }
            ],
            "DPremote": [
              // 函数级 DPremote（基于函数关联的 RP 计算）
              {
                "ElementId": 14242,
                "ElementTag": "DP",
                "Name": "Status",
                "Guid": "ad7834c2d-31e6-4814-b2ab-7fac95b972aba",
                "ParentElementId": 14241,
                "Attributes": "{\"Name\": \"Status\", \"NameDef\": \"HF_RFANCLASS.DISC_Fault.Status\"}",
                "DocumentId": 32
              }
            ]
          }
        ]
      },
      {
        "documentID": 97,
        "Name": "HF_FSECU_1.xml",
        "DP": [],
        "RP": [],
        "DPremote": [],
        "Functions": []
      }
    ]
  }
}
```

#### 3.2 无数据响应（code=2000）

当 `Level2` 无匹配文档时，`Children` 为空数组：

```json
{
  "code": 2000,
  "msg": "查询成功（无数据）",
  "data": {
    "Name": "ATA 27 HLS",
    "Children": [],
    "msg": "无Level2为「ATA 27 HLS」的文档"
  }
}
```

#### 3.3 失败响应（code=400）

当缺少 `level2` 参数时：

```json
{
  "code": 400,
  "msg": "缺少必传参数：level2",
  "data": null
}
```

### 4. 核心逻辑说明

- **DP/RP 来源**：文档的 `DP`/`RP` 直接从关系表 `DpDocuments`/`RpDocuments` 查询，而非筛选 `XmlElement`；
- **DPremote 计算**：基于 `RP.Guid` 关联 `XmlElement`（`pub_ref` 为 RP 的子元素，`dp` 为 `pub_ref.SrcGuid` 匹配的元素），SQL 逻辑如下：
  ```sql
  SELECT dp.* FROM dvadmin_itnt_xmlelement AS rp
  LEFT JOIN dvadmin_itnt_xmlelement AS pub_ref ON pub_ref.ParentElementId = rp.ElementId
  LEFT JOIN dvadmin_itnt_xmlelement AS dp ON dp.Guid = pub_ref.SrcGuid
  WHERE rp.Guid IN (%s) AND dp.ElementId IS NOT NULL;
  ```
- **去重处理**：`DP`/`RP`/`DPremote` 均按 `ElementId` 去重，避免重复数据。

## 三、POST 接口：维护 ATA 相关数据

### 1. 接口信息

- **接口路径**：`/api/system/functions/post_ATA_related_data_sql/`
- **请求方法**：`POST`
- **功能描述**：逆向维护 ATA 相关数据，支持：
  1. 文档与 RP/DP 元素的关联（`RpDocuments`/`DpDocuments`）；
  2. 函数的新增/更新（`Functions`）；
  3. 函数与 RP/DP 元素的关联（`RpFunctions`/`DpFunctions`）；
  4. 所有关系表的“先删旧关系、再建新关系”，确保数据一致性。

### 2. 请求参数

仅支持 **请求体（Body）JSON 参数**，无 URL 参数，核心结构与 `GET` 接口响应的 `data` 一致。

#### 2.1 请求体格式

```json
{
  "Name": "ATA 27 HLS", // Level2（ATA 二级分类，必填）
  "Children": [
    // 文档列表，每个元素为一个文档对象（必填，数组）
    {
      "documentID": 96, // 文档ID（XmlDocument.DocumentId，必填）
      "Name": "HF_FSECUCLASS.xml", // 文档文件名（非业务必要，仅用于日志）
      "DP": [
        // 文档关联的 DP 元素列表（可选，数组）
        {
          "Guid": "a84afaabb-3d51-4522-a3a4-e318881a119ea", // 元素 Guid（必填，用于查询 ElementId）
          "ElementTag": "A429Port", // 元素标签（非必要，不影响数据库，仅透传）
          "Name": "pi429_A1_052", // 元素名称（非必要，不影响数据库，仅透传）
          "ParentElementId": 80, // 父元素ID（非必要，不影响数据库，仅透传）
          "Attributes": "{\"Name\": \"pi429_A1_052\"}", // 元素属性（非必要，不影响数据库，仅透传）
          "DocumentId": 7 // 元素所属文档ID（非必要，不影响数据库，仅透传）
        }
      ],
      "RP": [
        // 文档关联的 RP 元素列表（可选，数组）
        {
          "Guid": "ada8ae160-2b91-4035-b94b-858853a7d853a", // 元素 Guid（必填）
          "ElementTag": "A429Port", // 非必要字段
          "Name": "pi429_A1_234_2", // 非必要字段
          "ParentElementId": 80, // 非必要字段
          "Attributes": "{\"Name\": \"pi429_A1_234_2\"}", // 非必要字段
          "DocumentId": 7 // 非必要字段
        }
      ],
      "DPremote": [], // 无需处理，接口忽略该字段
      "Functions": [
        // 文档关联的函数列表（可选，数组）
        {
          "FunctionID": 2, // 函数ID（可选，有则更新，无则新增）
          "FunctionName": "function2", // 函数名称（必填）
          "Expression": "a+b=2", // 函数表达式（可选，默认空字符串）
          "Description": "ATA 27 相关函数", // 函数描述（可选，默认带时间戳的自动描述）
          "DP": [
            // 函数关联的 DP 元素列表（可选，数组）
            {
              "Guid": "a84afaabb-3d51-4522-a3a4-e318881a119ea", // 元素 Guid（必填）
              "ElementTag": "A429Port", // 非必要字段
              "Name": "pi429_A1_052", // 非必要字段
              "ParentElementId": 80, // 非必要字段
              "Attributes": "{\"Name\": \"pi429_A1_052\"}", // 非必要字段
              "DocumentId": 7 // 非必要字段
            }
          ],
          "RP": [
            // 函数关联的 RP 元素列表（可选，数组）
            {
              "Guid": "ada8ae160-2b91-4035-b94b-858853a7d853a", // 元素 Guid（必填）
              "ElementTag": "A429Port", // 非必要字段
              "Name": "pi429_A1_234_2", // 非必要字段
              "ParentElementId": 80, // 非必要字段
              "Attributes": "{\"Name\": \"pi429_A1_234_2\"}", // 非必要字段
              "DocumentId": 7 // 非必要字段
            }
          ],
          "DPremote": [] // 无需处理，接口忽略该字段
        }
      ]
    }
  ]
}
```

#### 2.2 关键字段说明

| 字段名                | 类型    | 是否必填 | 说明                                                         |
| --------------------- | ------- | -------- | ------------------------------------------------------------ |
| Name（顶层）          | String  | 是       | Level2 分类名称，与查询接口一致                              |
| Children              | Array   | 是       | 文档列表，至少包含一个文档对象                               |
| Children[].documentID | Integer | 是       | 文档 ID，必须在 `XmlDocument` 中存在，否则接口返回 404       |
| Children[].DP/RP      | Array   | 否       | 元素列表，每个元素必须包含 `Guid`（用于查询 `ElementId`）    |
| Children[].Functions  | Array   | 否       | 函数列表，每个函数必须包含 `FunctionName`，`FunctionID` 可选 |
| Functions[].DP/RP     | Array   | 否       | 函数关联的元素列表，每个元素必须包含 `Guid`                  |

### 3. 响应格式

#### 3.1 成功响应（code=2000）

```json
{
  "code": 2000,
  "msg": "处理完成：文档1个，新增函数1个，更新0个；无效ID：\nID:abc→格式错误：abc",
  "data": {
    "Level2": "ATA 27 HLS",
    "Timestamp": "2025-10-14 16:30:00", // 接口执行时间戳
    "stats": {
      // 统计信息
      "updated_documents": 1, // 处理的文档数量
      "created_functions": 1, // 新增函数数量
      "updated_functions": 0, // 更新函数数量
      "total_relations_updated": 4, // 总维护的关系记录数量（DP/RP/函数关联）
      "invalid_func_ids": ["abc"], // 无效的 FunctionID 列表
      "invalid_func_id_reasons": ["格式错误：abc"] // 无效 ID 的原因
    }
  }
}
```

#### 3.2 失败响应（code=400/404/500）

- **缺少 Level2**：
  ```json
  {
    "code": 400,
    "msg": "JSON格式错误：缺少Name或Children字段",
    "data": null
  }
  ```
- **文档不存在**：
  ```json
  {
    "code": 404,
    "msg": "XML文档不存在：99",
    "data": null
  }
  ```
- **元素 Guid 不存在**：
  ```json
  {
    "code": 500,
    "msg": "执行失败：DP元素不存在（Guid：invalid-guid-123）",
    "data": null
  }
  ```

### 4. 核心逻辑说明

#### 4.1 数据定位规则

- **元素定位**：通过 `XmlElement.Guid` 查询 `ElementId`（用户无需传入 `ElementId`），若 `Guid` 不存在/重复，接口抛出错误；
- **函数判断**：
  - 若传入 `FunctionID` 且在 `Functions` 中存在 → 更新函数；
  - 若 `FunctionID` 不存在/未传入 → 新增函数（`Id` 为 `AutoField` 自增）。

#### 4.2 关系维护规则

所有关系表（`RpDocuments`/`DpDocuments`/`RpFunctions`/`DpFunctions`）均采用 **“先删后建”** 策略：

1. 删除当前主体（文档/函数）的所有旧关系；
2. 根据请求体中的元素列表，批量创建新关系；
3. 关系说明（`relation_note`）自动添加时间戳，格式为 `[2025-10-14 16:30:00] 自动维护：DP-文档96（元素Guid：xxx）`。

#### 4.3 事务保证

接口所有操作包裹在数据库事务中，若任一环节失败（如元素不存在、格式错误），则所有已执行的修改回滚，确保数据一致性。

## 四、注意事项

1. **路径斜杠**：所有接口路径必须以 `/` 结尾，否则 Django 会因 `APPEND_SLASH=True` 触发重定向，导致 POST 数据丢失；
2. **Guid 唯一性**：`XmlElement.Guid` 必须全局唯一，否则接口会抛出“Guid 重复”错误；
3. **文档存在性**：`Children[].documentID` 必须在 `XmlDocument` 中存在，否则接口返回 404；
4. **函数主键**：`Functions.Id` 已改为 `AutoField` 自增，无需手动维护，旧数据中 `Id=0` 的记录需手动清理。
