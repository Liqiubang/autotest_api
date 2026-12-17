# 深度接口自动化测试配置
import os

# 项目根目录（test_deep 的父目录）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 深度接口数据文件路径
DEEP_INTERFACE_DATA_FILE = os.path.join(_PROJECT_ROOT, "自助通深度接口自动化.txt")

# 期望响应码
EXPECTED_CODE = "000000"

# 模板重复新增期望响应码
DUPLICATE_CODE = "000501"

# 签名实名修改v3 使用的固定签名 id
REAL_NAME_MODIFY_SIG_ID = "11950242"

# 固定参数
DEEP_USERNAME = "15274438095"
DEEP_TIMESTAMP = "1786624399214"
DEEP_SIGNATURE = "a062bb844fb423bc5e9923e73f6651d5"
DEEP_API_NAME = "YZM2910712"

# 资质审核配置
# 新增资质后需要在智能运营平台审核通过的公司名称
QUALIFICATION_COMPANY_NAME = "北京星际光年科技有限公司"

# 签名审核配置
# 新增签名后需要在智能运营平台审核通过的公司名称
SIGNATURE_COMPANY_NAME = "深度新增v6"
