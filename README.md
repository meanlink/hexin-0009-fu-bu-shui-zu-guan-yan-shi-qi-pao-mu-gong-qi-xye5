# 复埠 · 水族馆演示气泡幕供气

潮窗水族科普站有 10 名当班员，水母走廊、潮汐互动帘和后厅幕共用一条空气总管。班前按纸表看上周压力、口头约开阀，容易漏看每日余量的低点、安排同一阀柜连续开关，或让多个节目同时耗尽共享流量。复埠把整点表压与余量记录转成可分配时段，签发员为每小时预留总管额度并出班前卡。操作者用卡确认回路、阀柜、时段及复位间隔。

| 角色 | 演示账号 | 主要任务 |
|---|---|---|
| 查阅 | viewer@demo.test | 看回路、压力历史、当班气量与已发布班前卡 |
| 排班 | operator@demo.test | 录样、拟合、登记演示和调整草稿 |
| 签发 | admin@demo.test | 有排班权限，签发、撤销及归还供气预算 |

演示密码为 `Demo2026!`。

## 一天的工作

1. 08:30，汇总工位夹的 `总管V-03_五日整点.csv` 读数，已有 11 月 20～24 日的 120 条合成记录。
2. 09:00，排班员运行 24 小时预测。11 月 25 日 16:00 附近可用余量约 213 L/min。
3. 09:18，打开 SHIFT-25 水母走廊气泡幕 B3。回路需 88 L/min，再多留 12 L/min。
4. 09:22，签发员发布 SHIFT-25。16:00 的总管预算扣除 100 L/min，同时该阀柜预留一小时停阀复位。
5. 09:30，潮汐互动帘 B7 想同在 16:00 开启，原要求 121 L/min，超出剩余气量并被拒绝。
6. 09:32，B7 修改为标定 95 L/min 加留 5 L/min，复查两个整点，签发独立回路开阀令。
7. 15:45，打印班前卡并核对 V-03。如果表演取消，撤销该令释放余量。历史卡保留其原安排并标示撤销。

## 启动与本地调试

```bash
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
```

| 层 | 本地连接 | 技术 |
|---|---|---|
| 前端 | [127.0.0.1:18348](http://127.0.0.1:18348) | Nginx 与原生 HTML、CSS、JS |
| 后端 | [127.0.0.1:19348/docs](http://127.0.0.1:19348/docs) | FastAPI、Python 3.11、JWT |
| 数据库 | 127.0.0.1:17848 | PostgreSQL 16 |
| 模型服务 | Compose 内部网络 | Redis 7 与 Python Worker |

变更后端使用 `docker compose up -d --build backend worker`，前端使用 `docker compose up -d --build frontend`。运行日志用 `docker compose logs -f backend worker` 查看。`docker compose down` 停止服务且保留数据卷。数据库、Redis、服务共享产物采用三个命名卷。

代码在 `backend/airlock/`、`backend/migrations/` 与 `frontend/aeration/`。域枚举 `DispatchState`、`BudgetState` 见 `backend/airlock/models.py`、`backend/migrations/10_aeration.sql`（持久化档期状态）和 `frontend/aeration/labels.js`。角色和任务状态位于 `backend/infra/roles.py`、`frontend/session.js`。

| 环境变量 | 操作 |
|---|---|
| `COMPOSE_PROJECT_NAME` | 容器名前缀 |
| `FRONTEND_PORT`、`BACKEND_PORT`、`DB_PORT` | 宿主机端口 |
| `DB_PASSWORD`、`JWT_SECRET` | 数据库和令牌签名 |
| `SEED_DEMO`、`DEMO_PASSWORD` | 启动自动种子与演示密码 |

## 预测和发布规则

把连续整点余量 (y_t) 作为 24 小时周期。至少需要覆盖两个日周期的连续 48 条记录，断档应先补录。首两天均值之差除以 24 初始化趋势；每小时减相应日均值，得到季节偏差初值。更新由加性 Holt-Winters 的水平、趋势、季节递推完成，系数为 0.34、0.07、0.25。以水平加预测步数乘趋势加对应季节项产生下 24 点，向下取整并限制在模拟表计范围内；暖机后的顺序单步误差返回 RMSE。固定输入和参数时可复现。表压用于班前对照，预测输入是独立入档的可用流量。

每次补测提升数据版次。新发布逐小时核对当前数据版的预测，扣除共享总管上所有已发布档，即使它们基于早先预测。单阀不允许重叠且必须保留其标定的复位间隔。发布和撤销锁定同一预算账本，因此同时抢占余量时至多有总管能承载的请求成功。已发布档期固定当时的小时预留证据，取消后历史卡仍显示证据。本地演示模拟排班，实际阀柜由站点值班员独立核对。

许可证见 [LICENSE](LICENSE)。
