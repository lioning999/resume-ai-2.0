#!/usr/bin/env python3
"""
API接口查询与验证Skill

功能：
1. show <endpoint>    - 显示接口详情
2. search <keyword>   - 搜索接口
3. validate <json>    - 验证请求体格式
4. example <endpoint> - 生成调用示例

使用方式：
/api show /auth/wechat-login
/api search "微信登录"
/api validate '{"code": "wx_code"}'
/api example /resume/diagnose

数据源：从docs/API接口规范.md读取
"""

import sys
import re
import json
import argparse
import functools
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple


# 常量定义
INTERFACE_PATTERN = r'### (POST|GET) (/\S+) — ([^\n]+)'
OVERVIEW_TABLE_PATTERN = r'\| 接口 \| 路径 \| 是否需要JWT \| 说明 \|\n\|-+\|-+\|-+\|-+\|\n((?:.*\n)*?)(?=\n###|$)'
ERROR_TABLE_PATTERN = r'\| HTTP状态码 \| 异常类名 \| 典型场景 \|\n\|-+\|-+\|-+\|\n((?:.*\n)*?)(?=\n###|$)'

# 预编译正则表达式
INTERFACE_REGEX = re.compile(INTERFACE_PATTERN)
OVERVIEW_REGEX = re.compile(OVERVIEW_TABLE_PATTERN)
ERROR_REGEX = re.compile(ERROR_TABLE_PATTERN)

# 端点前缀到示例生成函数的映射
ENDPOINT_EXAMPLES = {
    '/auth/wechat-login': lambda: """🔐 微信登录接口示例:

📥 请求:
```bash
curl -X POST "https://ai.zgnongda.cn/auth/wechat-login" \\
  -H "Content-Type: application/json" \\
  -d '{"code": "wx_code_from_wechat"}'
```

📤 成功响应:
```json
{
  "code": 200,
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "is_new_user": true,
    "diagnose_remain": 3,
    "optimize_remain": 0
  },
  "message": "登录成功"
}
```""",
    '/resume/diagnose': lambda: """📄 简历诊断接口示例:

📥 请求:
```bash
curl -X POST "https://ai.zgnongda.cn/resume/diagnose" \\
  -H "Authorization: Bearer your_jwt_token" \\
  -H "Content-Type: application/json" \\
  -d '{
    "job_description": "Java开发工程师，3年经验",
    "resume_text": "张三 | 手机: 138xxxx8888...\\n工作经历\\n..."
  }'
```

📤 成功响应:
```json
{
  "code": 200,
  "message": "诊断成功",
  "data": {
    "diagnose_result": {
      "dimensions": [...],
      "overall": {...},
      "summary": "..."
    },
    "diagnose_remain": 2
  }
}
```""",
    '/pay/create-order': lambda: """💰 创建订单接口示例:

📥 请求:
```bash
curl -X POST "https://ai.zgnongda.cn/pay/create-order" \\
  -H "Authorization: Bearer your_jwt_token" \\
  -H "Content-Type: application/json" \\
  -d '{"plan": 1}'
```

📤 成功响应:
```json
{
  "qr_code_url": "weixin://wxpay/bizpayurl?pr=xxx",
  "out_trade_no": "ORDER1a2b3c4d17139876541f2e3d",
  "amount": 1000,
  "plan": 1
}
```"""
}


class APIDocumentError(Exception):
    """API文档相关错误"""
    pass


class APISkill:
    """API接口查询与验证Skill"""

    def __init__(self, api_doc_path: Optional[str] = None):
        # 使用绝对路径，默认从脚本所在目录的docs子目录查找
        if api_doc_path is None:
            script_dir = Path(__file__).parent.parent
            self.api_doc_path = script_dir / "docs" / "API接口规范.md"
        else:
            self.api_doc_path = Path(api_doc_path)

        self._api_data = None  # 延迟加载
        self._endpoint_index = None  # 端点索引

    @property
    def api_data(self) -> Dict[str, Any]:
        """获取API数据（延迟加载）"""
        if self._api_data is None:
            self._load_api_document()
        return self._api_data

    @property
    def endpoint_index(self) -> Dict[str, Dict[str, Any]]:
        """获取端点索引（延迟构建）"""
        if self._endpoint_index is None:
            self._build_endpoint_index()
        return self._endpoint_index

    def _load_api_document(self) -> None:
        """加载API规范文档"""
        try:
            with open(self.api_doc_path, 'r', encoding='utf-8') as f:
                content = f.read()

            self._api_data = self._parse_api_document(content)
        except FileNotFoundError:
            raise APIDocumentError(f"API文档不存在: {self.api_doc_path}")
        except IOError as e:
            raise APIDocumentError(f"无法读取API文档: {e}")

    def _build_endpoint_index(self) -> None:
        """构建端点索引用于快速查找"""
        if self._api_data is None:
            self._load_api_document()

        self._endpoint_index = {}
        for interface in self._api_data.get("interfaces", []):
            path = interface["path"]
            self._endpoint_index[path] = interface

    def _parse_api_document(self, content: str) -> Dict[str, Any]:
        """解析API文档，提取结构化信息"""
        return {
            "interfaces": self._extract_interfaces(content),
            "overview": self._extract_overview(content),
            "error_codes": self._extract_error_codes(content)
        }

    def _extract_interfaces(self, content: str) -> List[Dict[str, Any]]:
        """从文档中提取接口信息"""
        interfaces = []

        for match in INTERFACE_REGEX.finditer(content):
            method, path, description = match.groups()
            interfaces.append({
                "method": method.strip(),
                "path": path.strip(),
                "description": description.strip()
            })

        return interfaces


    def _extract_overview(self, content: str) -> Dict[str, Any]:
        """提取接口总览"""
        overview = {}
        match = OVERVIEW_REGEX.search(content)

        if match:
            overview["table"] = match.group(1)

        return overview

    def _extract_error_codes(self, content: str) -> List[Dict[str, str]]:
        """提取错误码信息"""
        error_codes = []
        match = ERROR_REGEX.search(content)

        if match:
            rows = match.group(1).strip().split('\n')
            for row in rows:
                if row.strip() and '|' in row:
                    parts = [p.strip() for p in row.split('|') if p.strip()]
                    if len(parts) >= 3:
                        error_codes.append({
                            "http_code": parts[0],
                            "exception": parts[1],
                            "scenario": parts[2]
                        })

        return error_codes

    def show_endpoint(self, endpoint: str) -> str:
        """显示接口详情"""
        # 精确匹配
        if endpoint in self.endpoint_index:
            return self._format_interface_details(self.endpoint_index[endpoint])

        # 模糊匹配
        similar = self._find_similar_endpoints(endpoint)
        if similar:
            result = f"未找到精确匹配 '{endpoint}'，找到以下相似接口：\n\n"
            for interface in similar:
                result += f"• {interface['method']} {interface['path']} - {interface['description']}\n"
            return result

        return f"❌ 未找到接口: {endpoint}"

    def _find_similar_endpoints(self, endpoint: str) -> List[Dict[str, Any]]:
        """查找相似端点"""
        similar = []
        endpoint_lower = endpoint.lower()

        for interface in self.api_data.get("interfaces", []):
            path = interface["path"].lower()
            description = interface["description"].lower()

            # 简单的相似度匹配
            if (endpoint_lower in path or
                interface["path"].endswith(endpoint) or
                endpoint_lower in description):
                similar.append(interface)

        return similar

    def _format_interface_details(self, interface: Dict[str, Any]) -> str:
        """格式化接口详情输出"""
        result = f"📋 接口: {interface['method']} {interface['path']}\n"
        result += f"📝 描述: {interface['description']}\n\n"
        result += f"📖 详细内容请查看: {self.api_doc_path}\n"
        return result

    def search_interfaces(self, keyword: str) -> str:
        """搜索接口"""
        results = []
        keyword_lower = keyword.lower()

        for interface in self.api_data.get("interfaces", []):
            if (keyword_lower in interface["path"].lower() or
                keyword_lower in interface["description"].lower()):
                results.append(interface)

        if not results:
            return f"🔍 未找到包含 '{keyword}' 的接口"

        result_lines = [f"• {interface['method']} {interface['path']} - {interface['description']}"
                       for interface in results]

        return f"🔍 搜索 '{keyword}' 找到 {len(results)} 个接口:\n\n" + "\n".join(result_lines)

    def validate_request(self, endpoint: str, json_body: str) -> str:
        """验证JSON请求体格式

        注意：endpoint参数目前未使用，保留用于未来扩展以验证特定端点的请求格式。
        """
        try:
            data = json.loads(json_body)
            return f"✅ JSON格式验证通过\n\n{json.dumps(data, indent=2, ensure_ascii=False)}"
        except json.JSONDecodeError as e:
            return f"❌ JSON格式错误: {e}\n\n请检查JSON格式是否正确"

    def generate_example(self, endpoint: str) -> str:
        """生成调用示例"""
        # 使用预定义的示例映射
        if endpoint in ENDPOINT_EXAMPLES:
            return ENDPOINT_EXAMPLES[endpoint]()
        else:
            return f"📝 {endpoint} 的调用示例:\n\n请参考{self.api_doc_path}中的具体接口说明"


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='API接口查询与验证Skill')
    subparsers = parser.add_subparsers(dest='command', help='可用命令')

    # show命令
    show_parser = subparsers.add_parser('show', help='显示接口详情')
    show_parser.add_argument('endpoint', help='接口路径，如 /auth/wechat-login')

    # search命令
    search_parser = subparsers.add_parser('search', help='搜索接口')
    search_parser.add_argument('keyword', help='搜索关键词')

    # validate命令
    validate_parser = subparsers.add_parser('validate', help='验证JSON请求体')
    validate_parser.add_argument('endpoint', help='接口路径')
    validate_parser.add_argument('json_body', help='JSON请求体字符串')

    # example命令
    example_parser = subparsers.add_parser('example', help='生成调用示例')
    example_parser.add_argument('endpoint', help='接口路径')

    args = parser.parse_args()

    skill = APISkill()

    if args.command == 'show':
        print(skill.show_endpoint(args.endpoint))
    elif args.command == 'search':
        print(skill.search_interfaces(args.keyword))
    elif args.command == 'validate':
        print(skill.validate_request(args.endpoint, args.json_body))
    elif args.command == 'example':
        print(skill.generate_example(args.endpoint))
    else:
        parser.print_help()

if __name__ == '__main__':
    main()