"""支付路由：创建订单 + 回调 + 状态查询 + SSE推送"""
# [routes] 职责: 参数校验(Pydantic)+调用service+返回{code,data,message} | 禁止: DB操作,业务逻辑,直接调AI

import json
import asyncio
from datetime import datetime
from fastapi import APIRouter, Request, Response, HTTPException, Depends
from fastapi.responses import JSONResponse, StreamingResponse
from models import OrderCreateRequest, OrderStatusResponse
from services.payment import PaymentService, PaymentEventManager
from utils.jwt import get_current_openid
from utils.logger import get_logger
from database import AsyncDatabaseConnection
import aiomysql

router = APIRouter(prefix="/pay", tags=["payment"])
logger = get_logger(__name__)


@router.post("/create-order")
async def create_order(request: OrderCreateRequest, openid: str = Depends(get_current_openid)):
    logger.info(f"[PAYMENT] 收到支付下单请求，用户: {openid}, 套餐: {request.plan}")
    try:
        logger.info(f"[PAYMENT] 开始创建订单，openid: {openid}")
        result = await PaymentService.create_order(openid, request.plan)
        logger.info(f"[PAYMENT] 订单创建成功: {result}")
        return result
    except Exception as e:
        logger.error(f"[PAYMENT] 创建订单异常: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"创建订单失败: {str(e)}")


@router.post("/notify")
async def wechat_pay_notify(request: Request):
    try:
        body = await request.body()
        success = await PaymentService.process_payment_notify(request, body)
        if success:
            return JSONResponse(content={"code": "SUCCESS", "message": "成功"})
        else:
            return JSONResponse(content={"code": "FAIL", "message": "签名验证失败"}, status_code=400)
    except Exception as e:
        logger.error(f"回调处理异常: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="处理失败")


@router.get("/order-status/{out_trade_no}", response_model=OrderStatusResponse)
async def get_order_status(out_trade_no: str, openid: str = Depends(get_current_openid)):
    try:
        conn = await AsyncDatabaseConnection.get_connection()
        cursor = await conn.cursor(aiomysql.cursors.DictCursor)
        await cursor.execute(
            "SELECT status, amount, times, created_at, paid_at FROM orders WHERE out_trade_no = %s AND openid = %s",
            (out_trade_no, openid)
        )
        order = await cursor.fetchone()
        if cursor:
            await cursor.close()
        if conn:
            await AsyncDatabaseConnection.close_connection(conn)

        if not order:
            raise HTTPException(status_code=404, detail="订单不存在")

        def convert_datetime_to_iso(value):
            if value is None:
                return None
            if isinstance(value, datetime):
                return value.isoformat()
            return value

        return {
            "code": 200,
            "data": {
                "out_trade_no": out_trade_no,
                "status": order["status"],
                "amount": order["amount"],
                "times": order["times"],
                "created_at": convert_datetime_to_iso(order["created_at"]),
                "paid_at": convert_datetime_to_iso(order["paid_at"])
            },
            "message": "查询成功"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"查询订单失败: {str(e)}")


@router.get("/events/{out_trade_no}")
async def stream_payment_events(out_trade_no: str, openid: str = Depends(get_current_openid)):
    try:
        conn = await AsyncDatabaseConnection.get_connection()
        cursor = await conn.cursor()
        await cursor.execute(
            "SELECT out_trade_no FROM orders WHERE out_trade_no = %s AND openid = %s",
            (out_trade_no, openid)
        )
        order = await cursor.fetchone()
        await cursor.close()
        await AsyncDatabaseConnection.close_connection(conn)
        if not order:
            raise HTTPException(status_code=404, detail="订单不存在")
    except Exception:
        raise HTTPException(status_code=404, detail="订单验证失败")

    async def event_generator():
        try:
            logger.info(f"[SSE] 开始订阅订单支付事件: {out_trade_no}")
            queue = await PaymentEventManager.subscribe(out_trade_no)
            timeout = 600
            start_time = asyncio.get_event_loop().time()
            while True:
                wait_time = min(30, timeout - (asyncio.get_event_loop().time() - start_time))
                if wait_time <= 0:
                    logger.info(f"[SSE] 连接超时，关闭连接")
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=wait_time)
                    logger.info(f"[SSE] 收到事件: {event}")
                except asyncio.TimeoutError:
                    logger.debug(f"[SSE] 发送心跳保持连接")
                    yield f"data: {{\"heartbeat\": true}}\n\n"
                    continue
                logger.info(f"[SSE] 发送事件到客户端: {event}")
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("event") == "paid":
                    logger.info(f"[SSE] 收到支付成功事件，关闭连接")
                    break
        except asyncio.CancelledError:
            logger.info(f"[SSE] 连接被取消")
        except Exception as e:
            logger.error(f"[SSE] 事件推送异常: {e}")

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache", "Expires": "0", "Connection": "keep-alive"
        }
    )
