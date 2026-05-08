#!/bin/bash

# =================================================================
# AI 简历分析系统 — 一键部署与检查脚本
# =================================================================
# 版本：5.0.0
# 日期：2026-05-04
# =================================================================
#
# 【用途】
#   在 Ubuntu/Debian 服务器上一键部署 AI 简历分析系统。
#
# 【服务器目录结构（部署后）】
#   /var/local/resume-ai/                  ← PROJECT_DIR
#   ├── deploy.sh                          ← 本脚本
#   ├── nginx.conf.production              ← Nginx 主配置
#   ├── venv/                              ← Python 虚拟环境
#   ├── resume_api/                        ← BACKEND_DIR
#   │   ├── main.py                        ← 应用入口
#   │   ├── config.py                      ← 环境变量配置
#   │   ├── database.py                    ← 数据库连接池
#   │   ├── models.py                      ← Pydantic 模型
#   │   ├── middleware.py                  ← JWT 认证中间件
#   │   ├── requirements.txt               ← Python 依赖
#   │   ├── .env                           ← 环境变量（不入 git）
#   │   ├── routes/                        ← 路由层：auth / resume / payment
#   │   ├── services/                      ← 业务层：auth / resume / payment
#   │   ├── prompts/                       ← AI 提示词：diagnose.txt / optimize.txt
#   │   ├── utils/                         ← 工具函数
#   │   ├── cert/                          ← 微信支付证书
#   │   └── logs/                          ← 应用日志
#   ├── resume_web/                        ← 用户端前端静态文件
#   └── resume_admin/                      ← 管理后台前端静态文件
#
# 【执行步骤（按顺序）】
#   1. 检查项目文件    — 5个核心文件(ERROR) + 4个目录(WARN)
#   2. 安装系统依赖    — python3/nginx/ufw 等（无 Redis）
#   3. 配置 Python 环境 — venv + pip install
#   4. 设置权限        — 在启动服务前 fix 所有目录属主
#   5. 数据库（跳过）   — 手动管理 MySQL
#   6. 配置 systemd    — Gunicorn + Uvicorn Worker（单 worker）
#   7. 配置防火墙      — 开放 80/443/22，禁止 3306 外部访问
#   8. 配置 Nginx      — 反向代理 + SSL + 静态文件
#   9. 启动服务        — 健康检查验证
#
# 【生成的文件】
#   /etc/systemd/system/resume-api.service   systemd 服务
#   /etc/nginx/nginx.conf                    Nginx 主配置（覆盖）
#   /var/local/resume-ai/venv/               Python 虚拟环境
#   /var/local/resume-ai/resume_api/logs/    应用日志
#
# 【使用方法】
#   首次部署：
#     sudo bash deploy.sh → 选 1
#   强制清理重建：
#     CLEAN_DEPLOY=true sudo bash deploy.sh → 选 1
#   仅检查状态：
#     sudo bash deploy.sh → 选 3
#
# 【前置条件】
#   - Ubuntu/Debian 服务器，root 或 sudo 权限
#   - MySQL 已安装并创建 resume_ai 库
#   - .env 文件已配置（参考 .env.example）
#   - SSL 证书已放入 /etc/nginx/cert/
#
# =================================================================

set -e
set +H  # 禁用历史扩展，防止 !! 等特殊字符被解释

# ============================================================
# 颜色定义
# ============================================================
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# ============================================================
# 配置变量
# ============================================================
PROJECT_DIR="/var/local/resume-ai"
BACKEND_DIR="$PROJECT_DIR/resume_api"
VENV_DIR="$PROJECT_DIR/venv"
SERVICE_NAME="resume-api"
DOMAIN="ai.zgnongda.cn"
LOG_FILE="/var/log/resume-ai-deploy.log"

# 部署控制变量（可通过环境变量覆盖）
CLEAN_DEPLOY="${CLEAN_DEPLOY:-false}"
FORCE_RECREATE_VENV="${FORCE_RECREATE_VENV:-false}"
VENV_PYTHON_MIN_VERSION="3.8"

# ============================================================
# 实用函数
# ============================================================

# 版本比较函数 (纯Bash实现)
# 用法: version_compare "3.7" "3.8" 返回 1 (小于)
#        version_compare "3.9" "3.8" 返回 0 (大于等于)
version_compare() {
    local ver1=$1
    local ver2=$2

    # 分割版本号为数组
    IFS='.' read -ra ver1_arr <<< "$ver1"
    IFS='.' read -ra ver2_arr <<< "$ver2"

    # 逐部分比较
    for i in "${!ver1_arr[@]}"; do
        local num1=${ver1_arr[i]:-0}
        local num2=${ver2_arr[i]:-0}

        if (( num1 < num2 )); then
            echo "1"  # ver1 < ver2
            return
        elif (( num1 > num2 )); then
            echo "0"  # ver1 > ver2
            return
        fi
    done

    # 所有部分相等
    echo "0"  # ver1 >= ver2
    return
}

# ============================================================
# 日志函数
# ============================================================
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [INFO] $1" >> "$LOG_FILE"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [WARN] $1" >> "$LOG_FILE"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] [ERROR] $1" >> "$LOG_FILE"
}

log_step() {
    echo ""
    echo -e "${BLUE}========================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}========================================${NC}"
}

# ============================================================
# 加载环境配置
# ============================================================
load_env_config() {
    if [ ! -f "$BACKEND_DIR/.env" ]; then
        log_error ".env 文件不存在"
        return 1
    fi

    # 读取数据库配置并去除可能的换行符/回车符
    DB_NAME=$(grep "^DATABASE_NAME=" "$BACKEND_DIR/.env" 2>/dev/null | cut -d'=' -f2- | sed 's/^"\(.*\)"$/\1/' | sed "s/^'\(.*\)'$/\1/" | tr -d '\r\n' | tr -d '\n')
    DB_USER=$(grep "^DATABASE_USER=" "$BACKEND_DIR/.env" 2>/dev/null | cut -d'=' -f2- | sed 's/^"\(.*\)"$/\1/' | sed "s/^'\(.*\)'$/\1/" | tr -d '\r\n' | tr -d '\n')
    DB_PASS=$(grep "^DATABASE_PASSWORD=" "$BACKEND_DIR/.env" 2>/dev/null | cut -d'=' -f2- | sed 's/^"\(.*\)"$/\1/' | sed "s/^'\(.*\)'$/\1/" | tr -d '\r\n' | tr -d '\n')
    DB_HOST=$(grep "^DATABASE_HOST=" "$BACKEND_DIR/.env" 2>/dev/null | cut -d'=' -f2- | sed 's/^"\(.*\)"$/\1/' | sed "s/^'\(.*\)'$/\1/" | tr -d '\r\n' | tr -d '\n')

    # 设置默认值
    DB_NAME=${DB_NAME:-"resume_ai"}
    DB_USER=${DB_USER:-"resume_api"}
    DB_HOST=${DB_HOST:-"localhost"}

    export DB_NAME DB_USER DB_PASS DB_HOST

    return 0
}

# ============================================================
# 步骤1：检查项目文件
# ============================================================
check_project_files() {
    log_step "步骤1：检查项目文件"

    local all_ok=true

    # 检查项目目录
    if [ ! -d "$PROJECT_DIR" ]; then
        log_error "项目目录不存在: $PROJECT_DIR"
        return 1
    fi
    log_info "项目目录存在: $PROJECT_DIR"

    # ── ERROR 级：缺失则中止部署 ──
    local critical_files=(
        "$BACKEND_DIR/main.py"
        "$BACKEND_DIR/config.py"
        "$BACKEND_DIR/database.py"
        "$BACKEND_DIR/.env"
        "$BACKEND_DIR/requirements.txt"
    )
    for file in "${critical_files[@]}"; do
        if [ ! -f "$file" ]; then
            log_error "核心文件缺失: $file"
            all_ok=false
        else
            log_info "核心文件存在: $(basename $file)"
        fi
    done

    # ── WARN 级：缺失则警告但不中止 ──
    local warn_dirs=("routes" "services" "prompts" "utils")
    for dir in "${warn_dirs[@]}"; do
        local full_path="$BACKEND_DIR/$dir"
        if [ ! -d "$full_path" ] || [ -z "$(ls -A "$full_path" 2>/dev/null)" ]; then
            log_warn "目录不存在或为空: $full_path"
        else
            log_info "目录存在: $dir/ ($(ls -1 "$full_path" | wc -l) 个文件)"
        fi
    done

    # 检查 nginx 配置文件
    if [ ! -f "$PROJECT_DIR/nginx.conf.production" ]; then
        log_warn "nginx.conf.production 不存在: $PROJECT_DIR/nginx.conf.production"
    else
        log_info "nginx.conf.production 存在"
    fi

    # 检查管理后台前端目录
    local admin_dir="$PROJECT_DIR/resume_admin"
    if [ ! -d "$admin_dir" ] || [ -z "$(ls -A "$admin_dir" 2>/dev/null)" ]; then
        log_warn "resume_admin 目录不存在或为空: $admin_dir"
    else
        log_info "resume_admin 存在 ($(ls -1 "$admin_dir"/*.html 2>/dev/null | wc -l) 个页面)"
    fi

    # 创建必要的目录
    mkdir -p "$BACKEND_DIR/logs" "$BACKEND_DIR/cert"

    if [ "$all_ok" = false ]; then
        log_error "核心文件缺失，部署中止"
        return 1
    fi

    return 0
}

# ============================================================
# 步骤2：安装系统依赖（MVP 精简版）
# ============================================================
install_system_deps() {
    log_step "步骤2：安装系统依赖（MVP 精简版）"

    # 更新包索引
    log_info "更新包索引..."
    apt update -y &>/dev/null

    # 安装基础工具（移除 Redis）
    log_info "安装系统包..."
    apt install -y python3 python3-pip python3-dev build-essential bc nginx git lsof curl ufw fontconfig fonts-dejavu &>/dev/null

    log_info "系统依赖安装完成（MVP 精简版，Redis 已移除）"
    return 0
}

# ============================================================
# 步骤3：配置 Python 虚拟环境
# ============================================================
setup_python_env() {
    log_step "步骤3：配置 Python 虚拟环境"

    cd "$BACKEND_DIR"

    # 1. 智能版本检查与强制重建逻辑
    local should_recreate_venv=false

    # 强制重建选项
    if [ "$FORCE_RECREATE_VENV" = "true" ] || [ "$CLEAN_DEPLOY" = "true" ]; then
        log_info "强制重建虚拟环境 (FORCE_RECREATE_VENV=$FORCE_RECREATE_VENV, CLEAN_DEPLOY=$CLEAN_DEPLOY)..."
        should_recreate_venv=true
    fi

    # 检查虚拟环境完整性
    if [ -d "$VENV_DIR" ] && [ "$should_recreate_venv" = false ]; then
        if [ ! -f "$VENV_DIR/bin/activate" ] || [ ! -f "$VENV_DIR/bin/python" ]; then
            log_warn "检测到不完整的虚拟环境，重新创建..."
            should_recreate_venv=true
        fi
    fi

    # Python 版本兼容性检查
    if [ -d "$VENV_DIR" ] && [ "$should_recreate_venv" = false ] && [ -f "$VENV_DIR/bin/python" ]; then
        # 获取虚拟环境的 Python 版本
        VENV_PYTHON_VERSION=$($VENV_DIR/bin/python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null || echo "")
        # 获取系统 Python3 版本
        CURRENT_PYTHON_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null || echo "3.8")

        if [ -n "$VENV_PYTHON_VERSION" ] && [ -n "$CURRENT_PYTHON_VERSION" ]; then
            if [ "$VENV_PYTHON_VERSION" != "$CURRENT_PYTHON_VERSION" ]; then
                log_warn "Python版本不匹配 (虚拟环境: $VENV_PYTHON_VERSION, 系统: $CURRENT_PYTHON_VERSION)，重新创建虚拟环境..."
                should_recreate_venv=true
            elif [ "$(version_compare "$VENV_PYTHON_VERSION" "$VENV_PYTHON_MIN_VERSION")" = "1" ]; then
                log_warn "虚拟环境Python版本 ($VENV_PYTHON_VERSION) 低于最低要求 ($VENV_PYTHON_MIN_VERSION)，重新创建..."
                should_recreate_venv=true
            fi
        fi
    fi

    # 2. 创建或重建虚拟环境
    if [ "$should_recreate_venv" = true ] || [ ! -d "$VENV_DIR" ]; then
        if [ -d "$VENV_DIR" ]; then
            log_info "删除现有虚拟环境..."
            rm -rf "$VENV_DIR"
        fi

        log_info "创建 Python 虚拟环境..."
        python3 -m venv "$VENV_DIR"
        if [ $? -ne 0 ]; then
            log_error "虚拟环境创建失败"
            return 1
        fi
        log_info "虚拟环境创建成功"
    else
        log_info "虚拟环境已存在且版本兼容"
    fi

    # 3. 安装/更新依赖
    log_info "安装/更新 Python 依赖（这可能需要几分钟）..."
    source "$VENV_DIR/bin/activate"

    # 升级 pip 到最新版本
    pip install --upgrade pip &>/dev/null

    # 使用增强安装模式（升级并强制重新安装）
    log_info "使用增强模式安装依赖 (--upgrade --force-reinstall)..."
    if pip install --upgrade --force-reinstall -r "$BACKEND_DIR/requirements.txt"; then
        log_info "依赖安装成功"
    else
        log_warn "使用国内镜像源重试..."
        if pip install --upgrade --force-reinstall -r "$BACKEND_DIR/requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple; then
            log_info "依赖安装成功"
        else
            log_error "依赖安装失败"
            return 1
        fi
    fi

    # 4. 验证关键依赖（使用正确的导入名称）
    log_info "验证关键依赖..."
    # 特殊处理的包（导入名称与包名不同）
    python -c "from dotenv import load_dotenv" &>/dev/null || { log_error "关键依赖缺失: python-dotenv"; return 1; }
    python -c "import wechatpayv3" &>/dev/null || { log_error "关键依赖缺失: wechatpayv3"; return 1; }
    python -c "import openai" &>/dev/null || { log_error "关键依赖缺失: openai"; return 1; }
    # 标准导入的包
    for pkg in fastapi uvicorn gunicorn pymysql; do
        if ! python -c "import $pkg" &>/dev/null; then
            log_error "关键依赖缺失: $pkg"
            return 1
        fi
    done
    log_info "关键依赖验证通过"

    # 5. 设置权限
    chown -R www-data:www-data "$VENV_DIR"
    chmod -R 755 "$VENV_DIR"

    return 0
}

# ============================================================
# 步骤4：跳过数据库验证（已手动安装）
# ============================================================
skip_database_check() {
    log_step "步骤4：跳过数据库验证（已手动安装）"
    log_info "数据库已手动安装完成，跳过验证步骤"
    return 0
}

# ============================================================
# 步骤5：配置 systemd 服务
# ============================================================
setup_systemd_service() {
    log_step "步骤5：配置 systemd 服务"

    # 检查 gunicorn 是否存在
    if [ ! -f "$VENV_DIR/bin/gunicorn" ]; then
        log_error "gunicorn 未找到，虚拟环境可能不完整"
        return 1
    fi

    # 创建服务文件（更新命令）
    cat > /etc/systemd/system/$SERVICE_NAME.service << EOF
[Unit]
Description=AI Resume Analysis API
After=network.target mysql.service
Wants=mysql.service

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=$BACKEND_DIR
EnvironmentFile=$BACKEND_DIR/.env
Environment="PATH=$VENV_DIR/bin"
ExecStart=$VENV_DIR/bin/gunicorn \
    -w 1 \
    -k uvicorn.workers.UvicornWorker \
    main:app \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --keep-alive 5 \
    --max-requests 1000 \
    --max-requests-jitter 50 \
    --access-logfile $BACKEND_DIR/logs/gunicorn_access.log \
    --error-logfile $BACKEND_DIR/logs/gunicorn_error.log \
    --log-level info

Restart=always
RestartSec=10
MemoryMax=4G
MemorySwapMax=2G
LimitNOFILE=65535
Environment="FONTCONFIG_PATH=/etc/fonts"
Environment="FONTCONFIG_FILE=/etc/fonts/fonts.conf"

[Install]
WantedBy=multi-user.target
EOF

    systemctl daemon-reload
    systemctl enable $SERVICE_NAME
    log_info "systemd 服务配置完成"

    return 0
}

# ============================================================
# 步骤6：配置防火墙
# ============================================================
setup_firewall() {
    log_step "步骤6：配置防火墙"

    if command -v ufw &>/dev/null; then
        ufw allow 22/tcp &>/dev/null
        ufw allow 80/tcp &>/dev/null
        ufw allow 443/tcp &>/dev/null
        ufw deny 3306/tcp &>/dev/null

        if ! ufw status | grep -q "Status: active"; then
            echo "y" | ufw --force enable &>/dev/null || true
        fi
        log_info "防火墙配置完成"
    else
        log_warn "ufw 未安装，跳过防火墙配置"
    fi

    return 0
}

# ============================================================
# 步骤7：配置 Nginx
# ============================================================
setup_nginx() {
    log_step "步骤7：配置 Nginx 服务"

    # 复制 Nginx 配置文件
    if [ -f "$PROJECT_DIR/nginx.conf.production" ]; then
        log_info "📝 复制 Nginx 配置文件..."
        cp "$PROJECT_DIR/nginx.conf.production" "/etc/nginx/nginx.conf"
        chown root:root "/etc/nginx/nginx.conf"
        chmod 644 "/etc/nginx/nginx.conf"

        # 创建证书目录
        mkdir -p "/etc/nginx/cert"
        chmod 755 "/etc/nginx/cert"

        log_info "✅ Nginx 配置文件已复制"
    else
        log_error "❌ 未找到 nginx.conf.production 文件"
        return 1
    fi

    # 测试 Nginx 配置
    if nginx -t &>> "$LOG_FILE"; then
        log_info "✅ Nginx 配置测试通过"
    else
        log_error "❌ Nginx 配置测试失败"
        return 1
    fi

    # 重启 Nginx
    systemctl restart nginx
    systemctl enable nginx

    log_info "✅ Nginx 服务配置完成"
    return 0
}

# ============================================================
# 步骤8：启动服务
# ============================================================
start_services() {
    log_step "步骤8：启动服务"

    # 清理端口占用
    if lsof -i :8000 &>/dev/null; then
        log_warn "8000 端口被占用，正在清理..."
        fuser -k 8000/tcp 2>/dev/null || true
        sleep 2
    fi

    # 启动服务
    systemctl restart $SERVICE_NAME
    sleep 5

    if systemctl is-active --quiet $SERVICE_NAME; then
        log_info "后端服务启动成功"
    else
        log_error "后端服务启动失败"
        systemctl status $SERVICE_NAME --no-pager
        journalctl -u $SERVICE_NAME --no-pager -n 30
        return 1
    fi

    # 健康检查
    sleep 3
    if curl -s http://localhost:8000/health &>/dev/null; then
        log_info "健康检查通过"
    else
        log_warn "健康检查失败，请手动验证"
    fi

    return 0
}

# ============================================================
# 步骤9：设置权限
# ============================================================
setup_permissions() {
    log_step "步骤9：设置权限"

    # 设置项目目录权限
    chown -R www-data:www-data $PROJECT_DIR
    chmod 755 $BACKEND_DIR
    chmod 600 $BACKEND_DIR/.env

    # 设置日志文件权限
    mkdir -p "$(dirname $LOG_FILE)"
    touch "$LOG_FILE"
    chmod 644 "$LOG_FILE"

    # 设置应用日志目录权限
    mkdir -p "$BACKEND_DIR/logs"
    chown www-data:www-data "$BACKEND_DIR/logs"
    chmod 755 "$BACKEND_DIR/logs"

    # 预创建 gunicorn 日志文件并设置权限
    for logfile in "gunicorn_access.log" "gunicorn_error.log"; do
        log_path="$BACKEND_DIR/logs/$logfile"
        if [ ! -f "$log_path" ]; then
            touch "$log_path"
            chown www-data:www-data "$log_path"
            chmod 644 "$log_path"
            log_info "创建日志文件: $logfile"
        else
            # 确保现有文件权限正确
            chown www-data:www-data "$log_path" 2>/dev/null || true
            chmod 644 "$log_path" 2>/dev/null || true
        fi
    done

    if [ -d "$BACKEND_DIR/cert" ]; then
        chmod 700 "$BACKEND_DIR/cert"
        chmod 600 "$BACKEND_DIR/cert"/* 2>/dev/null || true
    fi

    # 修复 Gunicorn 权限问题
    mkdir -p /var/www
    chown -R www-data:www-data /var/www
    chmod 755 /var/www

    log_info "权限设置完成"
    return 0
}

# ============================================================
# 检查函数（用于验证）
# ============================================================
check_service() {
    local service_name=$1
    local display_name=$2

    echo -n "  检查 $display_name... "
    if systemctl is-active --quiet $service_name; then
        echo -e "${GREEN}✓ 运行中${NC}"
        return 0
    else
        echo -e "${RED}✗ 未运行${NC}"
        return 1
    fi
}

check_url() {
    local url=$1
    local display_name=$2

    echo -n "  检查 $display_name... "
    local http_code=$(curl -s -o /dev/null -w "%{http_code}" "$url" 2>/dev/null)
    if echo "$http_code" | grep -qE "200|301|302|405|422"; then
        echo -e "${GREEN}✓ 可访问 (HTTP $http_code)${NC}"
        return 0
    else
        echo -e "${RED}✗ 不可访问 (HTTP $http_code)${NC}"
        return 1
    fi
}

check_file() {
    local file_path=$1
    local display_name=$2

    echo -n "  检查 $display_name... "
    if [ -f "$file_path" ]; then
        echo -e "${GREEN}✓ 存在${NC}"
        return 0
    else
        echo -e "${RED}✗ 不存在${NC}"
        return 1
    fi
}

check_directory() {
    local dir_path=$1
    local display_name=$2

    echo -n "  检查 $display_name... "
    if [ -d "$dir_path" ]; then
        echo -e "${GREEN}✓ 存在${NC}"
        return 0
    else
        echo -e "${RED}✗ 不存在${NC}"
        return 1
    fi
}

check_python_package() {
    local package_name=$1

    echo -n "  检查 $package_name 包... "
    if $VENV_DIR/bin/python -c "import $package_name" &>/dev/null; then
        echo -e "${GREEN}✓ 已安装${NC}"
        return 0
    else
        echo -e "${RED}✗ 未安装${NC}"
        return 1
    fi
}



# ============================================================
# 主部署流程
# ============================================================
deploy() {
    log_step "AI 简历分析系统一键部署（MVP 精简版）"

    echo "开始时间: $(date)"
    echo "日志文件: $LOG_FILE"
    echo ""

    # 清理环境（确保没有旧的虚拟环境和服务）
    clean_environment

    # 执行部署步骤（权限在 systemd 之前，确保服务启动时目录可写）
    check_project_files || exit 1
    install_system_deps || exit 1
    setup_python_env || exit 1
    setup_permissions || exit 1
    skip_database_check || exit 1
    setup_systemd_service || exit 1
    setup_firewall || exit 1
    setup_nginx || exit 1
    start_services || exit 1

    echo ""
    log_info "部署完成！"
}

# ============================================================
# 检查流程
# ============================================================
check_deployment() {
    log_step "部署验证检查（MVP 精简版）"

    local all_ok=true

    echo ""
    echo "1. 系统服务状态："
    echo "-----------------------------------------"
    check_service "resume-api" "后端 API 服务" || all_ok=false
    check_service "nginx" "Nginx 服务" || all_ok=false
    check_service "mysql" "MySQL 服务" || all_ok=false
    # Redis 已移除，不再检查

    echo ""
    echo "2. 文件和目录："
    echo "-----------------------------------------"
    check_directory "$VENV_DIR" "Python 虚拟环境" || all_ok=false
    check_file "$BACKEND_DIR/.env" ".env 配置文件" || all_ok=false
    check_file "$BACKEND_DIR/requirements.txt" "requirements.txt" || all_ok=false
    check_file "$PROJECT_DIR/nginx.conf.production" "nginx.conf.production" || all_ok=false
    check_directory "$BACKEND_DIR/cert" "证书目录" || true  # 证书可选

    echo ""
    echo "3. 网络访问："
    echo "-----------------------------------------"
    check_url "http://localhost:8000/" "后端 API 根路径" || all_ok=false
    check_url "http://localhost:8000/health" "健康检查接口" || all_ok=false
    check_url "http://localhost:8000/docs" "API 文档" || all_ok=false

    # 如果配置了域名，也检查域名
    if grep -q "DOMAIN" "$BACKEND_DIR/.env" 2>/dev/null; then
        DOMAIN=$(grep "^DOMAIN=" "$BACKEND_DIR/.env" | cut -d'=' -f2- | sed 's/^"\(.*\)"$/\1/' | sed 's|^https\?://||')
        check_url "https://$DOMAIN/health" "前端健康检查" || true
    fi

    echo ""
    echo "4. Python 依赖："
    echo "-----------------------------------------"
    check_python_package "fastapi" || all_ok=false
    check_python_package "gunicorn" || all_ok=false
    check_python_package "uvicorn" || all_ok=false
    check_python_package "pymysql" || all_ok=false
    check_python_package "wechatpayv3" || all_ok=false
    check_python_package "openai" || all_ok=false

    echo ""
    echo "5. 数据库状态："
    echo "-----------------------------------------"
    echo "   数据库已手动安装完成，跳过验证"
    echo -e "   ${GREEN}✓ 跳过验证${NC}"

    echo ""
    echo "6. 服务日志（最近5条）："
    echo "-----------------------------------------"
    journalctl -u resume-api --no-pager -n 5 2>/dev/null || echo "  无日志"

    echo ""
    echo "========================================="
    if [ "$all_ok" = true ]; then
        echo -e "${GREEN}✓ 所有检查通过！部署成功！${NC}"
    else
        echo -e "${YELLOW}⚠️  部分检查未通过，请查看上方详情${NC}"
    fi
    echo "========================================="

    return 0
}

# ============================================================
# 修复函数
# ============================================================
fix_common_issues() {
    log_step "自动修复常见问题（MVP 精简版）"

    local fixed=false

    # 修复虚拟环境
    if [ ! -f "$VENV_DIR/bin/activate" ]; then
        log_warn "虚拟环境损坏，重新创建..."
        rm -rf "$VENV_DIR"
        setup_python_env && fixed=true
    fi

    # 修复服务
    if ! systemctl is-active --quiet $SERVICE_NAME; then
        log_warn "服务未运行，尝试启动..."
        systemctl restart $SERVICE_NAME && fixed=true
        sleep 3
    fi

    # 修复权限
    if [ -f "$BACKEND_DIR/.env" ]; then
        local perm=$(stat -c "%a" "$BACKEND_DIR/.env" 2>/dev/null)
        if [ "$perm" != "600" ]; then
            log_warn "修复 .env 文件权限..."
            chmod 600 "$BACKEND_DIR/.env"
            fixed=true
        fi
    fi

    # 跳过数据库验证（已手动安装）
    log_info "数据库已手动安装完成，跳过验证步骤"

    if [ "$fixed" = true ]; then
        log_info "修复完成"
    else
        log_info "未发现需要修复的问题"
    fi

    return 0
}

# ============================================================
# 清理函数
# ============================================================
clean_environment() {
    log_step "清理环境（MVP 精简版）"

    # 停止服务
    if systemctl is-active --quiet $SERVICE_NAME; then
        log_info "停止服务 $SERVICE_NAME..."
        systemctl stop $SERVICE_NAME
    fi

    # 禁用服务
    if systemctl is-enabled --quiet $SERVICE_NAME; then
        log_info "禁用服务 $SERVICE_NAME..."
        systemctl disable $SERVICE_NAME
    fi

    # 删除服务文件
    if [ -f "/etc/systemd/system/$SERVICE_NAME.service" ]; then
        log_info "删除服务文件..."
        rm -f "/etc/systemd/system/$SERVICE_NAME.service"
        systemctl daemon-reload
    fi

    # 删除虚拟环境
    if [ -d "$VENV_DIR" ]; then
        log_info "删除虚拟环境..."
        rm -rf "$VENV_DIR"
    fi

    # 清理端口占用
    if lsof -i :8000 &>/dev/null; then
        log_info "清理 8000 端口占用..."
        fuser -k 8000/tcp 2>/dev/null || true
    fi

    log_info "环境清理完成"
    return 0
}

# ============================================================
# 主函数
# ============================================================
main() {
    # 检查权限
    if [ "$EUID" -ne 0 ]; then
        log_error "请使用 sudo 运行此脚本"
        exit 1
    fi

    # 创建日志目录
    mkdir -p "$(dirname $LOG_FILE)"

    # 显示当前部署配置
    echo ""
    echo -e "${YELLOW}当前部署配置（MVP 精简版）：${NC}"
    echo -e "  CLEAN_DEPLOY: $CLEAN_DEPLOY"
    echo -e "  FORCE_RECREATE_VENV: $FORCE_RECREATE_VENV"
    echo -e "  VENV_PYTHON_MIN_VERSION: $VENV_PYTHON_MIN_VERSION"
    echo ""

    # 显示菜单
    echo ""
    echo -e "${BLUE}╔══════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║     AI 简历分析系统 - 一键部署与检查工具 v4.0${NC}"
    echo -e "${BLUE}║             MVP 精简版 - 移除 Redis、metrics${NC}"
    echo -e "${BLUE}╚════════════════════════════════════╝${NC}"
    echo ""
    echo "请选择操作："
    echo "  1) 完整部署（首次安装）"
    echo "  2) 清理环境（清除旧的虚拟环境和服务）"
    echo "  3) 仅检查部署状态"
    echo "  4) 检查并修复常见问题"
    echo "  5) 重启服务"
    echo "  6) 查看服务日志"
    echo "  7) 退出"
    echo ""
    read -p "请输入选项 [1-7]: " choice

    case $choice in
        1)
            deploy
            check_deployment
            ;;
        2)
            clean_environment
            ;;
        3)
            check_deployment
            ;;
        4)
            fix_common_issues
            check_deployment
            ;;
        5)
            log_info "重启服务..."
            systemctl restart $SERVICE_NAME
            sleep 3
            check_service $SERVICE_NAME "后端 API 服务"
            ;;
        6)
            journalctl -u $SERVICE_NAME -f
            ;;
        7)
            echo "退出"
            exit 0
            ;;
        *)
            log_error "无效选项"
            exit 1
            ;;
    esac

    echo ""
    echo "完成！"
}

# 运行主函数
main
