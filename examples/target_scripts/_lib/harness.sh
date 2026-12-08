#!/bin/bash
# =============================================================================
#  harness.sh —— 板端输出协议骨架（参考实现）
#
#  这里只有"输出协议"，没有任何测试逻辑：颜色、日志、结果登记、MEASURE
#  事实行、汇总行与退出码。每条 case 的 run.sh source 本文件后，只需实现
#  自己的测试，然后调用：
#
#    source "$(dirname "$0")/../../_lib/harness.sh"
#    harness_init "DEMO-001" "$@"     # 解析 --no-color / -v，初始化
#    say "..."                        # 打印并写日志
#    dbg "..."                        # 仅 -v
#    measure "count=4" "value=42"     # 上报事实，阈值判定在主机
#    res <SELECTOR> <PASS|FAIL> <detail>   # 登记一条结论
#    on_exit "清理命令..."            # 注册退出时执行的清理（LIFO）
#    finish                           # 打印汇总行并按结论退出
#
#  主机侧契约（openfct/criteria.py）：
#    MEASURE {"schema":1,"case":"<CASE-ID>","metrics":{...}}
#    汇总行  <name> <PASS|FAIL> <detail>   （未配判据的旧路径判定）
#
#  设计约束：
#   - 板端只报事实不做阈值判定：阈值属于主机 config.criteria，改判据
#     不用重传脚本；
#   - measure 的值按 JSON 字面量输出：数字不带引号，字符串转义，
#     null/true/false 保持字面量；
#   - finish 的汇总行是人工可读报告，也是旧路径判定的唯一依据。
# =============================================================================

USE_COLOR=1
VERBOSE=0
CASE_ID=""
LOG_FILE=""
T0=0
NPASS=0
NFAIL=0
FINISHED=0
declare -a SUM=()
declare -a CLEANUP=()

h_now_ns() {
    local ns
    ns="$(date +%s%N 2>/dev/null)"
    if [ -z "$ns" ] || [ "$ns" = "N" ]; then
        ns=$(( $(date +%s) * 1000000000 ))
    fi
    printf '%s' "$ns"
}

h_json_escape() {
    # 只处理字符串值里最常见的两种字符；换行等控制字符会原样保留，
    # 板端上报值应避免包含换行。
    printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'
}

h_is_number() {
    [[ "$1" =~ ^-?[0-9]+([.][0-9]+)?([eE][+-]?[0-9]+)?$ ]]
}

h_cleanup() {
    local i
    for ((i=${#CLEANUP[@]}-1; i>=0; i--)); do
        eval "${CLEANUP[i]}" 2>/dev/null || true
    done
    if [ "$FINISHED" != "1" ]; then
        say "${RED}==> ABORTED（未调用 finish）${N}" 2>/dev/null || \
            say "==> ABORTED（未调用 finish）"
    fi
}

harness_init() {
    CASE_ID="$1"; shift || true
    while [ $# -gt 0 ]; do
        case "$1" in
            -v|--verbose) VERBOSE=1 ;;
            --no-color)   USE_COLOR=0 ;;
            *) echo "未知参数: $1" >&2; exit 2 ;;
        esac
        shift
    done

    if [ -z "$CASE_ID" ]; then
        echo "harness_init 缺少 CASE_ID" >&2
        exit 2
    fi

    if [ "$USE_COLOR" = "1" ] && [ -t 1 ]; then
        G=$'\033[32m'; R=$'\033[31m'; Y=$'\033[33m'
        B=$'\033[1m';  N=$'\033[0m'
    else
        G=; R=; Y=; B=; N=
    fi

    LOG_FILE="/var/log/openfct_${CASE_ID}.log"
    mkdir -p "$(dirname "$LOG_FILE")" 2>/dev/null || LOG_FILE="/tmp/openfct_${CASE_ID}.log"
    : > "$LOG_FILE" 2>/dev/null || LOG_FILE="/tmp/openfct_${CASE_ID}.log"

    T0="$(h_now_ns)"
    trap h_cleanup EXIT

    say "${B}============================================================${N}"
    say "${B} ${CASE_ID} 板端用例${N}"
    say " $(date '+%F %T')   $(uname -r 2>/dev/null || echo unknown)"
    say "${B}============================================================${N}"
    say ""
}

log() { echo "[$(date '+%F %T')] $*" >> "$LOG_FILE" 2>/dev/null; }
say() { printf '%s\n' "$*"; log "$*"; }
dbg() { if [ "$VERBOSE" = "1" ]; then say "      $*"; fi; return 0; }

res() {   # res <SELECTOR> <PASS|FAIL> <detail>
    SUM+=("$(printf ' %-14s %s' "$1" "$2")|$3")
    if [ "$2" = "PASS" ]; then
        NPASS=$((NPASS+1)); say "  ${G}[PASS]${N} $1 — $3"
    else
        NFAIL=$((NFAIL+1)); say "  ${R}[FAIL]${N} $1 — $3"
    fi
}

on_exit() {   # on_exit "命令字符串"（可多次注册，后注册的先执行）
    CLEANUP+=("$1")
}

# ---------------------------------------------------------------------------
# 结构化事实上报（判据在主机 config，板端只测不说对错）
#   measure <key=value> ...
#   值里的纯数字不带引号；null / true / false 保持 JSON 字面量；
#   其余一律按字符串转义。
# ---------------------------------------------------------------------------
measure() {
    local kv k v body="" line
    for kv in "$@"; do
        k="${kv%%=*}"; v="${kv#*=}"
        [ -n "$k" ] || continue
        case "$v" in
            null|true|false) ;;
            *)
                if ! h_is_number "$v"; then
                    v="\"$(h_json_escape "$v")\""
                fi
                ;;
        esac
        body="$body${body:+,}\"$k\":$v"
    done
    line="MEASURE {\"schema\":1,\"case\":\"$CASE_ID\",\"metrics\":{$body}}"
    printf '%s\n' "$line"
    log "$line"
}

finish() {
    local ms e stat det
    ms=$(( ($(h_now_ns) - T0) / 1000000 ))
    say "${B}============================================================${N}"
    say "${B} 汇总${N}"
    say "------------------------------------------------------------"
    # 这一行是主机侧结果行解析（旧路径）的唯一判据；过程行的 [PASS] 不算。
    for e in "${SUM[@]}"; do
        stat="${e%%|*}"; det="${e#*|}"
        printf "%s  %s\n" "$stat" "$det"
        log "$stat  $det"
    done
    say "------------------------------------------------------------"
    say " PASS=${G}$NPASS${N}  FAIL=${R}$NFAIL${N}   耗时 ${ms} ms"
    say "${B}============================================================${N}"
    [ "$NFAIL" -eq 0 ] && say "${G}${B}==> PASS${N}" || say "${R}${B}==> FAIL${N}"
    FINISHED=1
    exit "$NFAIL"
}
