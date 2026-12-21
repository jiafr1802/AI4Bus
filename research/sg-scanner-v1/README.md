# Market Scanner V1 · 新加坡销量验证

2026 年 12 月 21 日，新加坡时间。首轮新增 API 费用 S$0。

[下载 8 页 Excel](AI4Bus-SG-V1.xlsx) · [实测汇总](sample/summary.json) · [筛选偏差与受影响商品 ID](sample/diagnostics.json)

研究目标是只输入市场，从多个品类发现值得继续研究的商品。V1 使用预先选取的 31 个 Lazada SG 榜单入口做验证，程序会从细分榜定位到 All 综合榜。当前结果反映热门商品样本，尚未覆盖全部类目与长尾商品。

## 这轮得到了什么

31 个综合榜共 619 个不同商品 ID，主要请求发生在 14:52–14:55。587 个销量标签显示整数，32 个使用 k 缩写。工作表「商品明细」G 列保留标签，H 列用于整数比较，I 列可筛选。

| 用法 | 商品数 | 依据 |
| --- | ---: | --- |
| 可比整数 | 531 | 近 30 天标签明确，名次与合计检查通过，已配对记录中没有跨榜冲突 |
| 只看量级 | 20 | 合计检查通过，页面仅显示缩写 |
| 待核查 | 68 | 3 个合计有差异的榜共 59 条，另外 9 条跨榜冲突 |

310 条可同时核对首屏卡片和页面字段，另外 309 条取自同页返回的结构化标签。186 个商品可在细分榜配对，177 个销量标签相同。复读 10 个页面，179 个匹配榜位的销量标签均未变化。复读间隔只有数分钟，无法判断增长。17 条复购记录单独排除。

### 为什么不能直接用已售数

在[汽车护理工具榜](https://www.lazada.sg/trending/Car-Care-Detailing-Tools-Top-Deals-This-Month/893982725)第 9 名，商品 13695112997 的 30 天销量标签为 9，同页未注明周期的 `itemSoldCnt` 为 1,010。在两个字段均有值的 385 条可比商品中，把门槛设为 300，按 30 天标签选出 70 条，换用后者会选出 81 条。差异见「销量偏差」页。

全部 163 个已售数空值都集中在近 30 天销量 5 至 20 之间。保留空值，不能当作零。仅用 `rankingScore` 核查榜单的一致性。公开标签无法独立验证结算、退款、规格销量和精确截止时间，也不应拿来直接估算市场总量。

## 正在研究与下一步

1. **普通类目与热榜的差异。** 先用 [Omkar Cloud](https://www.omkar.cloud/auth/sign-up) 的免费计划验证普通类目、热门商品与闪购。比较价格和商品 ID 的覆盖率，按销量区间统计缺失。文档样例单独保存在 [documentation.json](sample/documentation.json)。
2. **Shopee 月销的含义。** [公开榜抽查](sample/public_checks.json)中保护膜榜 30 条月销为 257–7,846。前两条来自同一店铺。用 [Ecomblade](https://ecomblade.com/docs/products/search/shopee/) 已验证账号的免费搜索额度做同商品、同时间抽查，比较月销、店铺集中度和同款重复率。月销时间窗确认前单独保存。
3. **TikTok Shop 数据质量。** 第三方公开样本有币种与价格异常，仓库中的 [107 款历史样本](../../generated/sg-storage-screening.csv) 属于另一时段。下一轮优先核对已有授权导出的地区、币种、订单与件数，再决定是否接入。
4. **从固定入口走向自动发现。** 记录候选目录中每个节点的成功、空结果、不可访问和重复情况。分层抽取普通商品与头部商品，使用多个日期的独立快照检验入选商品的稳定性。跨平台保留原始时间窗与来源。

## 离线复现

在本目录执行，Python 3.10 及以上。默认回放只读取本地快照，生成独立结果目录，无需账号。

```bash
python scanner.py replay
python scanner.py keys
python free_checks.py plan
```

完整测试和页面解析还需要 lxml。已用 Python 3.12 和 lxml 6.1.1 验证。

```bash
python -m pip install -r requirements.txt
python -m unittest -v test_scanner
```

[首次观测](sample/observations.json)中的 tier 为单榜初检。以回放后 report.json 的 products 和 summary 为最终结果，包含跨榜检查和[复读](sample/second.json)。本目录只保留整理后的字段，未附原始网页。

确认有权访问和使用相关数据后，可运行 `python scanner.py live --country SG --retest` 重读相同入口。此命令会联网，结果会随榜单变化。Shopee 搜索快照和第三方抽查单独记录，不会在此命令中重建。程序只验证了新加坡市场。

可选接口读取本地环境变量 `ECOMBLADE_API_KEY`、`OMKAR_API_KEY`。请勿提交密钥。授权前请核对账户的免费计划、可用额度、自动充值及计费状态。当前只验证了无密钥响应和模拟接口逻辑，真实授权返回仍待核验。未启用付费类目请求和定时任务。

## 前期研究

- [通用选品模型设计](notes/AI4Bus-通用选品模型研究设计.md)
- [候选自动发现试验](notes/AI4Bus-SG-候选自动发现试验.md)
- [平台接入与成本测算](notes/AI4Bus-SG-Market-Scanner.md)

前期文档中的覆盖量和成本属于方案估算。本次实测以本目录的快照和 Excel 为准。
