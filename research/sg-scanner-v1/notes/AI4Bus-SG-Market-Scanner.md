# AI4Bus · 从 SG 生成跨平台扫描队列

2026 年 12 月 21 日 · 研究用试算与实现说明

**首轮建议**　先花很少的请求核验三个平台的分类和字段，再跑广度样本。把“所有已知类目都尝试过”“每类都取到了有效商品”“拿到了所有在售商品”分开报告。这里的价格按第一种目标估算，不能对后两种目标作保证。

## 一、只给市场后，系统从哪里拿数据

平台接入只配置一次。新加坡注册表保存 SG、SGD、Asia/Singapore、来源、允许用途、凭证引用、目录刷新方式、最大请求量、上限和字段定义。用户无需先选品类。供应商账户权限和许可证需要事先具备，购买积分本身不解决数据授权问题。

### Shopee SG

- **商家或联盟授权。** 优先从[商家开放平台](https://open.shopee.com/developer-guide)核实 SG 店铺可用的分类树，店铺接口中的 GetCategory 可[参考客户端定义](https://pkg.go.dev/github.com/ultramcu/go-shopee#Client.GetCategory)。[新加坡联盟](https://shopee.sg/m/shopee-affiliate-program-igref)标注免费加入，[联盟接口](https://help.shopee.sg/portal/10/article/191702-API-Access)提供商品、品牌、优惠列表。能获取的范围及研究用途需按批准的权限判断，不能把联盟推广池直接当全站商品库。
- **可计价路径。** [Omkar 的分类列表](https://www.omkar.cloud/tools/shopee-scraper/categories)按 country=sg 返回两级目录。[公开套餐](https://www.omkar.cloud/tools/shopee-scraper/pricing)每月含 1,000 次免费请求。示例中有 27 个一级和 233 个二级 ID，含支付、餐饮和服务入口。先原样登记，再标记非实物和混合类目。本次用全部 233 个算预算上界。更深层级仍需补官方或有权使用的类目映射。
- **按类取品。** [Ecomblade 的 Shopee 接口](https://ecomblade.com/docs/products/category/shopee/)接受 platform=shopee、country=SG、categoryId、page，可传 categoryLevel。两个供应商的 ID 与层级编号先抽查兼容性。每页最多 20 条，2 个购买积分。[关键词检索](https://ecomblade.com/docs/products/search/shopee/)允许使用每月免费积分，同价每页 2 分，100 免费积分理论上能查 50 页，必须有查询词。可用目录名自动生成这些词，结果只作搜索样本。
- **权限边界。** [Shopee SG 服务条款第 3 节](https://help.shopee.sg/portal/4/article/77148)对自动监控和复制内容有书面许可要求。部署前确认来源能合法提供数据、允许内部选品分析、存储与历史比较。有疑问时先走商家许可、经认可的导出或商用数据合同，条款不明的来源留空。不要将前台网页当作可任意批量使用的接口。

### Lazada SG

- **先取分类树。** [开放平台](https://open.lazada.com/apps/doc/doc?docId=108139&nodeId=10397)的 GetCategoryTree 对应 /category/tree/get，按 SG 站点和应用权限接入。拿到 parent、ID 和叶子标识后构建路径。商家商品接口需确认授权范围。[联盟 Datafeed Manager](https://pages.lazada.sg/wow/i/sg/corp/affiliate-advertising?hybrid=1)宣传每天刷新六次，适合核实商品、价格和活动。没有确认该账号是否可用、是否可做内部研究、能覆盖多少商品或提供成交字段，不纳入免费承诺。
- **可计价路径。** 本次只读上面公开页面的分类导航，12 个父节点、114 个子入口、112 个去重链接。其中 91 个形如 /shop-…/，另 21 个留待确认，未发送商品请求。[Omkar 的分类接口](https://www.omkar.cloud/tools/lazada-scraper/category-products)接收新加坡分类链接或短名称、country=sg、page，默认按 popularity，每页 40 条，上限 200 页。[价格](https://www.omkar.cloud/tools/lazada-scraper/pricing)为每月 1,000 次免费，Starter 标示 US$16/月含 20,000 次。适用权限和剩余额度需另核。
- **实测边界。** 免注册试用的验证组件未加载，页面保留了示例。公开示例的 40 个 ID 互不相同，40 条有价，17 条有非空 sold_count，覆盖率 42.5%。没有统一时间窗。样本标签为笔记本电脑，但其中有键盘，说明仅靠目录无法保证同用途。未回销量字段要保存为 null。
- **替代路径。** [Ecomblade 的 Lazada 分类接口](https://ecomblade.com/docs/products/category/lazada/)需要该来源可识别的 categoryId，每页最多 20 条、2 个购买积分，支持 popularity、newest 等。不能把 112 个菜单链接直接当 ID。先拿分类树，再按路径和商品回验。其文档示例可能为其他国家和币种，不能当成真实 SG 数据。

### TikTok Shop SG

- [商家 API](https://partner.tiktokshop.com/docv2/page/6507ead7b99d5302be949ba9)需获得店铺授权。[联盟创作者接口](https://partner.tiktokshop.com/docv2/page/search-open-collaboration-products-202405)只涵盖所在地区开放合作的商品。市场榜单可考虑第三方 Kalodata，单独标注渠道和估算性质。
- [类目榜](https://www.kalodata.com/open-center/docs?endpoint=%2Fopenapi%2Fv1%2Ftiktok%2Fcategory%2Frank)用 POST /tiktok/category/rank，region=SG、currency=SGD、date_range=last30Day、page_size=100、page_number 从 1 起。一级广度用 category_level=1，需要覆盖末级时改成 3 并省略 category_ids，按页枚举，减少逐父级查询。榜单可见类目仍可能遗漏没有成交或未收录的类目。
- [商品榜](https://www.kalodata.com/open-center/docs?endpoint=%2Fopenapi%2Fv1%2Ftiktok%2Fproduct%2Frank)用 POST /tiktok/product/rank，每次只传一个核实过的 category_ids 元素。近 30 天按 revenue 拉首屏。下一轮再试 launch_date 或 revenue_growth_rate，先检查换排序有没有新增商品。两个接口文档均标示每 10 秒 10 个请求，先按更保守的账户共享限流执行。商品销量字段的原始拼写为 sales_volumn。
- [直接 API 计价](https://www.kalodata.com/open-center/pricing)按单次榜单结果每百行向上取整，每档 0.1 积分。1–100 条同价。单独的导出接口按行收 0.01 积分，不能混用。1 积分约 US$0.10，按 [1 美元约 1.30 新元](https://numbers.sg/currency/usd-to-sgd/) 做预算，每个非空榜单页约 S$0.013。[仓库历史](https://github.com/jiafr1802/AI4Bus/blob/main/docs/life-aesthetics-research.md#L55-L65)一次拿到 29 个一级类目。一级 ID 直接查商品是否覆盖其后代须先验。失败曾产生扣费，先查账再补。
- [仓库现有脚本](https://github.com/jiafr1802/AI4Bus/blob/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6/scripts/kalodata_query.py#L20-L63)固定第一页、默认最多 10 次尝试和 1 积分，不能直接承担预计 30 次的任务。保留原有预算保护，单独建立整轮预算、分页、限流、请求日志和断点续跑。仓库历史余额不能当作今天的可用余额。

## 二、怎样保持全品类可核查

1. **冻结目录版本。** 每个平台独立维护市场、节点 ID、父 ID、深度、名称、完整路径、是否末级、来源、采集时间。只有二级数据时写“可见二级”，不能自行标成末级。可用 [Google 商品分类](https://support.google.com/merchants/answer/6324436?hl=en)找遗漏，不把它的节点数当本地分母。
2. **每类先拿一页。** 大类之间轮流派发，优先覆盖从未访问过的节点。对同一层级分开计算。第二轮按新增商品族、不确定性和增长潜力分配深度，给长期没访问的节点保留轮换名额。发现新类目自动加入下一批。
3. **先小量验收。** 任选三个不同大类，分别核对地区、币种、分类含义、价格单位、ID 稳定性、商家、销量口径。样本有异常时停止该路径，不能自动改成其他站点或更贵的来源。三类均达标才扩大。供应商的 success 不保证响应有商品或属于新加坡。
4. **监控覆盖。** 每个节点分类为待处理、未授权、映射待核、成功有货、确认空类、响应失败、重复页。尝试率按已请求节点数除以目标节点数，有效覆盖率按返回至少一条同类有效商品的节点数除以目标节点数。额外报告空类、待核、失败和未知类目范围。下级 ID 重复、页内容重复、字段变化、预算不足就停止并记录原因。
5. **按用途保留原始值。** 主键含市场、平台、商品 ID、规格 ID 和观察时间。将同一商品的多次榜单曝光另存关联表。保留价格区间、排名、卖家、币种、销量原字段、统计窗口、广告标记和来源。未知周期的已售数字和 30 天销量分列，不把不同渠道相加当市场规模。
6. **约束花费。** 请求前按来源预留费用，事务记录唯一任务和状态。返回后登记供应商请求 ID、账单、实际行数。超时先对账，确认未扣费或支持幂等后才重试。不同积分不能互相抵扣。调度程序只处理已获授权的来源，正式部署需在服务端实现鉴权、访问控制、保留期限和单轮停机阈值。

## 三、单轮成本怎么计算

[公开资费目录](https://ecomblade.com/docs/catalog.json)在本次核验时版本为 2026-12-18.1。SG 小包为 S$6.50 购入 2,500 积分，分类页 2 积分即 S$0.0052，Shopee 和 Lazada 都是购买积分专用。[美元价目](https://ecomblade.com/pricing/)最低 US$5。余额、首次充值、按量价值是三个不同数字。Kalodata 当前最低充值金额没有可靠的公开确认。

| 规模与前提 | 计算 | 估计数据用量价值 |
|---|---|---:|
| 零新增付费验证 | Omkar 两个免费账户额度内查目录或商品，已验证 Ecomblade 账号用赠分做 Shopee 搜索。暂不调用付费商品分类与 Kalodata | S$0，覆盖不完整 |
| 推荐的广度样本 | Shopee 233 类各 20 条，Lazada 91 个分类链接各 40 条走免费额度，TikTok 29 类各 100 条并加 1 次类目榜 | S$1.60 |
| Lazada 改用购买积分 | 前提是全部 112 个入口成功映射 ID。Shopee 和 Lazada 每类 20 条，TikTok 同上，最多 9,800 个位置 | S$2.18 |
| 各站假设有 1,000 个有效末级节点 | 两站走 Ecomblade 各 20 条，TikTok 每类 20 或 100 条。10 页类目榜，1,000 页商品榜 | S$23.53 |
| 同样假设，每站每类 100 条 | 两站各需 5,000 个 20 条分页，TikTok 成本不变 | S$65.13 |

- 以上按一次排序、一次时间窗、没有重试计算。用小额包面值估算，批量采购会有折扣。若类目数恰好是 100 的整数倍，末页探测可能多 1 次请求，单独预留。假设 1,000 个节点只为测试规模。真实全末级报价需先取得三个平台各自可用的类目清单。
- 推荐方案有 233 + 91 + 30 = 354 个预计商品或榜单请求，另有免费目录刷新和映射验证。没有拿到 TikTok 实际类目之前，可预生成的任务是 233 + 91 + 1 = 325 个。上限 11,200 个位置，不保证条条有货、完整或唯一。本次没有发送付费请求。若正式启用，首轮建议用 S$2 的按量预算作预警，超过就暂停，充值和月费须分开控制。
- [Omkar Lazada](https://www.omkar.cloud/tools/lazada-scraper/pricing)免费额度有月度上限，连续跑 91 个入口，整月最多容纳 10 个这样的完整轮次，前提是不做其他查询。权限不合适时，选择有明确使用许可的合同接口。例如 [TMO](https://www.tmogroup.asia/services/ecommerce-datasets/)介绍新加坡 Shopee、Lazada 数据覆盖，需单独询价，不把合同假设成免费。
- 另核对了按结果计费的备选。以 [Memo23 Shopee](https://apify.com/memo23/shopee-scraper) Free 档每千条 US$0.40、每次启动至少 US$0.005 为例，233 类各启动一次、每类最多 20 张商品卡，假设均按 1 GB 以内的启动单位结算，约 US$3.03，[Apify](https://apify.com/pricing) Free 每月含 US$5 用量，Starter 页面标价 US$19，需核对订阅周期和余量。该方案只作比价，第三方工具的计费不证明许可或 SG 交付质量。此前以 [TopAPI](https://apify.com/topapi/shopee-scraper) 的低价作过估算，但分类卡片不保证销量，且[运行元数据](https://api.apify.com/v2/acts/topapi~shopee-scraper)在核对时近 30 天 10 次中只有 2 次成功。该统计跨地区，未用来估计新加坡失败率。
- 不含授权采购、税费、汇兑手续费、服务器、存储、模型调用、人工审核、详情与评论。先用分页和结构化字段生成候选，不必逐个商品调用大模型。搜索趋势、社区、Amazon.sg 等来源尚未计价。[Google Ads](https://developers.google.com/google-ads/api/docs/keyword-planning/generate-keyword-ideas)可在有权限时按 URL 发现需求词，[新加坡统计局](https://data.gov.sg/datasets/d_e9ef18f5c10191a1798c49b7ae88d37f/view)提供公开价格背景。二者不提供三站商品成交。

## 四、运行配套程序

Python 3.10 以上，无第三方库。解压后在目录执行。默认离线，所有命令均不读凭证、不发付费请求，输出路径必须是新文件。

```bash
python market_scanner.py
python market_scanner.py --out plan.json
python market_scanner.py --level 3 --out first-leaf-page.json
python market_scanner.py --refresh-docs --out refreshed-plan.json
python -m unittest -v test_market_scanner
```

- market_snapshot.json 只含公开示例中的数字 ID、导航路径与字段统计。example_plan.json 已含首次请求的 325 个参数模板及 21 个待核路径。数据提供方的正式接口还要单独授权接入。
- --refresh-docs 仅访问两份供应商示例、一张目录导航页和一份公开资费目录。结构不兼容会停下，不能当成实盘刷新。文档链接变化时改用已获准的分类导出。
- 若已有获准使用的 Kalodata 同一 SG 类目层级连续响应，把原始响应对象按页放进 JSON 数组，每页 100 条、末页不足 100 条。使用 `python market_scanner.py --level 3 --kalodata-pages sg-pages.json --out sg-plan.json` 可用真实 ID 生成每类商品榜请求。导入前需由调用方确认日期、层级、页码与站点一致。已封装的 AI4Bus 请求日志应提取 response 字段。程序在未提供三级目录时不估计该层总开销。
- 这是一份请求规划器，不包含生产环境的付费执行、跨平台 ID 对照、凭证托管和后台定时运行。调试时先看输出中的 pending_lazada_paths、jobs_by_provider、baseline_including_directory。
