"""清洗正则测试 — 验证 C-01 到 C-06"""
import re
import sys
import os

# 确保能导入项目模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 直接测试正则（不依赖 Config）
CLEAN_PATTERN = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]')

tests = []

def test(name, input_text, expected_contains, expected_not_contains=None):
    """运行单个测试"""
    result = CLEAN_PATTERN.sub('', input_text)
    passed = True
    errors = []
    for s in expected_contains:
        if s not in result:
            passed = False
            errors.append(f'  FAIL: 期望保留 "{s}" 但被删除了')
    if expected_not_contains:
        for s in expected_not_contains:
            if s in result:
                passed = False
                errors.append(f'  FAIL: 期望删除 "{repr(s)}" 但仍存在')
    status = "PASS" if passed else "FAIL"
    tests.append((name, status, errors))
    print(f"[{status}] {name}")
    for e in errors:
        print(e)
    if passed:
        print(f"        输入({len(input_text)}字) → 输出({len(result)}字)")
    print()

# ============================================================
# C-01: 邮箱保留
# ============================================================
test(
    "C-01 邮箱保留",
    input_text="联系方式：zhangsan@example.com 或 lisi@company.cn",
    expected_contains=["zhangsan@example.com", "lisi@company.cn", "@"]
)

# ============================================================
# C-02: URL保留
# ============================================================
test(
    "C-02 URL保留",
    input_text="GitHub: https://github.com/user/project\n文档: http://docs.example.com",
    expected_contains=["https://github.com/user/project", "://", ".com"]
)

# ============================================================
# C-03: 特殊字符保留
# ============================================================
test(
    "C-03 特殊字符保留",
    input_text="技能: C++, C#, Python(提升30%), 频道#general, 变量 user_name&foo=bar",
    expected_contains=["C++", "C#", "30%", "#general", "user_name", "&", "=", "+"]
)

# ============================================================
# C-04: 正常中文不变
# ============================================================
test(
    "C-04 正常中文不变",
    input_text="张三\n求职意向：高级前端工程师\n教育背景：清华大学 计算机科学 本科 2018-2022",
    expected_contains=["张三", "求职意向", "高级前端工程师", "清华大学", "计算机科学"]
)

# ============================================================
# C-05: 乱码删除
# ============================================================
test(
    "C-05 乱码删除",
    input_text="正常文本\x00NULL字符\x1fUS字符\x7fDEL字符\x9fAPC字符",
    expected_contains=["正常文本"],
    expected_not_contains=["\x00", "\x1f", "\x7f", "\x9f"]
)

# ============================================================
# C-06: 空格保留
# ============================================================
test(
    "C-06 空格保留",
    input_text="熟练掌握 Python Django 框架，有 3 年 Web 开发经验",
    expected_contains=[" ", "Python Django", "Web 开发"]
)

# ============================================================
# 汇总
# ============================================================
total = len(tests)
passed = sum(1 for _, s, _ in tests if s == "PASS")
failed = total - passed
print(f"{'='*50}")
print(f"结果: {passed}/{total} 通过" + (f", {failed} 失败" if failed else " 全部通过!"))

sys.exit(0 if failed == 0 else 1)
