"""支付服务：订单创建 + 微信支付回调 + SSE事件推送"""
# [services] 职责: 业务逻辑+DB操作+第三方API | 禁止: 直接处理HTTP请求参数

import json
import time
import uuid
import hashlib
import asyncio
import logging
import os
from datetime import datetime
from config import Config
from database import AsyncDatabaseConnection
import aiomysql
from wechatpayv3 import WeChatPay, WeChatPayType

MCHID = Config.WECHAT_PAY_MCH_ID

with open(Config.WXPAY_PRIVATE_KEY_PATH, 'r') as f:
    PRIVATE_KEY = f.read()

CERT_SERIAL_NO = Config.WXPAY_CERT_SERIAL_NO
APIV3_KEY = Config.WXPAY_APIV3_KEY
APPID = Config.WECHAT_PAY_APPID
NOTIFY_URL = Config.WECHAT_PAY_NOTIFY_URL

from utils.logger import get_logger, mask_openid
LOGGER = get_logger("payment")

PARTNER_MODE = False
PROXY = None
TIMEOUT = (10, 30)

with open(Config.WXPAY_PUBLIC_KEY_PATH, 'r') as f:
    PUBLIC_KEY = f.read()

PUBLIC_KEY_ID = Config.WXPAY_PUBLIC_KEY_ID

wechatpay = WeChatPay(
    wechatpay_type=WeChatPayType.NATIVE,
    mchid=MCHID,
    private_key=PRIVATE_KEY,
    cert_serial_no=CERT_SERIAL_NO,
    apiv3_key=APIV3_KEY,
    appid=APPID,
    notify_url=NOTIFY_URL,
    logger=LOGGER,
    partner_mode=PARTNER_MODE,
    proxy=PROXY,
    timeout=TIMEOUT,
    public_key=PUBLIC_KEY,
    public_key_id=PUBLIC_KEY_ID
)


class PaymentEventManager:
    _queues = {}
    _lock = asyncio.Lock()

    @classmethod
    async def subscribe(cls, out_trade_no: str) -> asyncio.Queue:
        LOGGER.info(f"[PAYMENT_EVENT] 订阅订单事件: {out_trade_no}")
        async with cls._lock:
            if out_trade_no not in cls._queues:
                LOGGER.info(f"[PAYMENT_EVENT] 创建新队列: {out_trade_no}")
                cls._queues[out_trade_no] = asyncio.Queue(maxsize=1)
            else:
                LOGGER.info(f"[PAYMENT_EVENT] 使用现有队列: {out_trade_no}")
            return cls._queues[out_trade_no]

    @classmethod
    async def notify_paid(cls, out_trade_no: str):
        LOGGER.info(f"[PAYMENT_EVENT] 开始发送支付成功事件: {out_trade_no}")
        async with cls._lock:
            if out_trade_no not in cls._queues:
                LOGGER.info(f"[PAYMENT_EVENT] 为订单 {out_trade_no} 创建新队列")
                cls._queues[out_trade_no] = asyncio.Queue(maxsize=1)
            queue = cls._queues[out_trade_no]
            try:
                if queue.full():
                    LOGGER.info(f"[PAYMENT_EVENT] 队列已满，移除旧事件")
                    await queue.get()
                event_data = {"event": "paid", "out_trade_no": out_trade_no}
                await queue.put(event_data)
                LOGGER.info(f"[PAYMENT_EVENT] 事件已放入队列: {event_data}")
            except asyncio.QueueFull:
                LOGGER.warning(f"[PAYMENT_EVENT] 队列已满且无法处理: {out_trade_no}")


class PaymentService:
    @staticmethod
    async def create_order(openid: str, plan: int) -> dict:
        plans = {
            1: {"price": Config.OPTIMIZE_PLAN_1_PRICE, "times": Config.OPTIMIZE_PLAN_1_TIMES},
            2: {"price": Config.OPTIMIZE_PLAN_2_PRICE, "times": Config.OPTIMIZE_PLAN_2_TIMES}
        }
        if plan not in plans:
            raise ValueError("无效的套餐类型")

        plan_info = plans[plan]
        amount = plan_info["price"]
        times = plan_info["times"]

        openid_hash = hashlib.md5(openid.encode()).hexdigest()[:8]
        timestamp = int(time.time())
        random_suffix = uuid.uuid4().hex[:6]
        out_trade_no = f"ORDER{openid_hash}{timestamp}{random_suffix}"
        if len(out_trade_no) > 32:
            out_trade_no = out_trade_no[:32]

        try:
            code, message = wechatpay.pay(
                description=f"简历优化套餐{plan}：{times}次",
                out_trade_no=out_trade_no,
                amount={'total': amount},
                pay_type=WeChatPayType.NATIVE
            )
            if code != 200:
                raise Exception(f"下单失败: {message}")

            resp = json.loads(message)
            qr_code_url = resp.get("code_url")
            await PaymentService._save_order(openid, out_trade_no, plan, amount, times)

            return {"qr_code_url": qr_code_url, "out_trade_no": out_trade_no, "amount": amount, "plan": plan}
        except Exception as e:
            LOGGER.error(f"创建订单失败: {e}", exc_info=True)
            raise

    @staticmethod
    async def _save_order(openid: str, out_trade_no: str, plan: int, amount: int, times: int):
        conn = None
        cursor = None
        try:
            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor()
            await cursor.execute(
                "INSERT INTO orders (openid, out_trade_no, plan, amount, times, status, created_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (openid, out_trade_no, plan, amount, times, 'pending', datetime.now())
            )
            await conn.commit()
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)

    @staticmethod
    async def process_payment_notify(request, body: bytes) -> bool:
        try:
            headers = dict(request.headers)
            sdk_headers = {
                'Wechatpay-Signature': headers.get('wechatpay-signature', ''),
                'Wechatpay-Signature-Type': headers.get('wechatpay-signature-type', ''),
                'Wechatpay-Nonce': headers.get('wechatpay-nonce', ''),
                'Wechatpay-Timestamp': headers.get('wechatpay-timestamp', ''),
                'Wechatpay-Serial': headers.get('wechatpay-serial', ''),
            }
            for key in sdk_headers:
                if isinstance(sdk_headers[key], bytes):
                    sdk_headers[key] = sdk_headers[key].decode('utf-8')
                sdk_headers[key] = str(sdk_headers[key])

            LOGGER.info(f"[PAYMENT] SDK headers: {sdk_headers}")
            LOGGER.info(f"[PAYMENT] 回调数据长度：{len(body)}")

            result = wechatpay.callback(sdk_headers, body)
            LOGGER.info(f"[PAYMENT] 回调验证结果类型：{type(result)}")

            if result is None:
                LOGGER.error("[PAYMENT] 回调验证失败")
                return False

            if isinstance(result, bytes):
                result = json.loads(result.decode('utf-8'))

            if not isinstance(result, dict):
                LOGGER.error(f"[PAYMENT] 结果不是字典，类型：{type(result)}")
                return False

            if result.get("event_type") != "TRANSACTION.SUCCESS":
                LOGGER.info(f"[PAYMENT] 忽略非支付成功事件：{result.get('event_type')}")
                return True

            if "resource" not in result:
                LOGGER.error(f"[PAYMENT] 回调数据格式错误：{result}")
                return False

            transaction = result["resource"]
            out_trade_no = transaction.get("out_trade_no")
            transaction_id = transaction.get("transaction_id")

            if not out_trade_no or not transaction_id:
                LOGGER.error(f"[PAYMENT] 缺少必要字段：out_trade_no={out_trade_no}, transaction_id={transaction_id}")
                return False

            LOGGER.info(f"[PAYMENT] 支付成功，订单号：{out_trade_no}, 交易号：{transaction_id}")
            await PaymentService._update_order_and_issue_benefits(out_trade_no, transaction_id)
            LOGGER.info(f"[PAYMENT] 订单处理成功：{out_trade_no}")
            return True
        except Exception as e:
            LOGGER.error(f"[PAYMENT] 处理支付回调失败：{e}", exc_info=True)
            return False

    @staticmethod
    async def _update_order_and_issue_benefits(out_trade_no: str, transaction_id: str):
        LOGGER.info(f"[PAYMENT] 开始更新订单状态，订单号: {out_trade_no}")
        conn = None
        cursor = None
        try:
            conn = await AsyncDatabaseConnection.get_connection()
            cursor = await conn.cursor()
            await cursor.execute('START TRANSACTION')

            await cursor.execute(
                "SELECT openid, times, status, transaction_id FROM orders WHERE out_trade_no = %s FOR UPDATE",
                (out_trade_no,)
            )
            order = await cursor.fetchone()
            if not order:
                LOGGER.warning(f"[PAYMENT] 订单不存在: {out_trade_no}")
                raise ValueError("订单不存在")

            openid, times, current_status, current_transaction_id = order
            LOGGER.info(f"[PAYMENT] 订单信息: openid={mask_openid(openid)}, times={times}, "
                        f"status={current_status}, transaction_id={transaction_id}")

            if current_status == 'paid':
                if current_transaction_id == transaction_id:
                    LOGGER.info(f"[PAYMENT] 订单已支付，相同transaction_id重复回调，幂等返回成功: {out_trade_no}")
                    await conn.commit()
                    await PaymentEventManager.notify_paid(out_trade_no)
                    return
                else:
                    LOGGER.warning(f"[PAYMENT] 订单已支付但transaction_id不匹配: {out_trade_no}")
                    raise ValueError("订单已支付但交易号不匹配")

            if current_status != 'pending':
                LOGGER.warning(f"[PAYMENT] 订单状态不是pending: {out_trade_no}, status={current_status}")
                raise ValueError(f"订单状态异常: {current_status}")

            await cursor.execute(
                "UPDATE orders SET status = 'paid', transaction_id = %s, paid_at = %s "
                "WHERE out_trade_no = %s AND status = 'pending' "
                "AND (transaction_id IS NULL OR transaction_id = %s)",
                (transaction_id, datetime.now(), out_trade_no, transaction_id)
            )
            order_updated = cursor.rowcount

            if order_updated == 0:
                await cursor.execute(
                    "SELECT status, transaction_id FROM orders WHERE out_trade_no = %s", (out_trade_no,)
                )
                check_row = await cursor.fetchone()
                if check_row and check_row[0] == 'paid' and check_row[1] == transaction_id:
                    LOGGER.info(f"[PAYMENT] 订单已在其他请求中处理，幂等返回成功: {out_trade_no}")
                    await conn.commit()
                    await PaymentEventManager.notify_paid(out_trade_no)
                    return
                else:
                    LOGGER.error(f"[PAYMENT] 订单状态更新失败，可能并发冲突: {out_trade_no}")
                    raise ValueError("订单状态更新失败，可能并发冲突")

            await cursor.execute(
                "UPDATE members SET optimize_remain = optimize_remain + %s WHERE openid = %s",
                (times, openid)
            )

            diagnose_times = times * Config.FREE_DIAGNOSE_TIMES
            await cursor.execute(
                "UPDATE members SET diagnose_remain = diagnose_remain + %s WHERE openid = %s",
                (diagnose_times, openid)
            )

            await conn.commit()
            await PaymentEventManager.notify_paid(out_trade_no)
            LOGGER.info(f"[PAYMENT] 事务提交成功，会员缓存已失效")
        except Exception as e:
            LOGGER.error(f"[PAYMENT] 处理订单失败: {e}")
            if conn:
                await conn.rollback()
            raise
        finally:
            if cursor:
                await cursor.close()
            if conn:
                await AsyncDatabaseConnection.close_connection(conn)
