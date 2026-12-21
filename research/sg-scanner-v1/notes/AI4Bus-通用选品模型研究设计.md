# AI4Bus 通用选品模型研究设计

2026 年 12 月 21 日　基于 [main 分支 0b68bf8](https://github.com/jiafr1802/AI4Bus/commit/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6) 的讨论稿

**核心研究问题**　在相同调研费、试错预算和时间内，换到一个从未做过的场景，这个模型能否比人工经验、销量榜和现有评分法，更早找出值得验证的机会，并少花冤枉钱？

场景可以从一个人群、一种需求、一个渠道、一类货源或一笔预算出发。候选商品可以由团队给定，也可以由系统提出。系统必须记录两种入口，分别评价“找得全不全”和“选得好不好”。

## 一、模型每次判断什么

一次决策由 **场景、商品方案、决策时点和可选动作** 共同定义。同一件货换市场、改组合、换获客渠道，应该产生新的评估记录。

| 组成 | 每次需要说明的内容 | 可复用的部分 |
|---|---|---|
| 场景 | 服务谁、解决什么任务、市场和渠道、流量来源、可用资金、人力、履约方式、观察期限 | 输入结构、缺失字段处理、版本管理 |
| 目标 | 例如 30 天净贡献、回款天数或限定损失内能验证多少机会 | 目标函数接口、预算和风险约束 |
| 商品方案 | 规格、套装单位、供应条件、目标售价、交付承诺、对应替代品 | 商品关联、单位换算、证据追溯 |
| 观察 | 来源、市场、卖家、时间窗口、采样方法、测量值、折扣及缺失原因 | 快照保存、去重、缺失与冲突检查 |
| 决策和结果 | 选了什么、还可选什么、当时为什么选、花了多少钱、事后表现 | 评估流程和更新规则 |

**例子**　假设同一款商品每卖一件，在广告前可贡献 6 个货币单位。渠道 A 的获客成本试算为 2，则每件余 4。渠道 B 的获客成本假设为 8，则每件亏 2。若渠道 C 还没有获客数据，模型应给出“保本获客成本为 6，先验证能否低于 6”。三次判断共用同一算式，证据和行动不同。实际还要单独计入存货损失与启动成本。

经营上要回答两类不同的问题。

- **卖不卖**　给定期限内，预计能卖几件、每件留下多少、最差可能损失多少。若成本或销量缺失，先给保本条件和情景范围，不编造盈利概率。
- **现在查什么**　新证据最有可能推翻哪一个决策，获得它要多少钱。一个值得先查的候选，完全可能最后被排除。

## 二、为什么要改现有模型

| 仓库中的事实或本次离线复核 | 对通用模型的影响 |
|---|---|
| [9 条人工候选](https://github.com/jiafr1802/AI4Bus/blob/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6/data/candidates.csv)、[40 条线缆链接的取样说明](https://github.com/jiafr1802/AI4Bus/blob/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6/docs/methodology.md#L3-L15) 和 [107 条收纳商品记录](https://github.com/jiafr1802/AI4Bus/blob/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6/generated/sg-storage-screening.csv) 属于三个不同的数据层次。 | 不能把它们当作 156 个带成败标签的经营样本。保留机会、页面、SKU、试验、结果之间的关联。 |
| 40 条记录含 13 种原始 product_type，只有 1 条标作 mixed_kit。107 条中有 79 条包含多个 SKU。 | 搜索命中、潜在替代和规格可比是三个判断，做价格对比前要知道买到的单位。 |
| [筛选脚本](https://github.com/jiafr1802/AI4Bus/blob/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6/scripts/analyze_search_case.py#L10-L54) 指定了深查商品 ID，部分备选按当次榜位标记。 | 可作为案例判断或人工偏好的记录。不能把“被深查”当“经营成功”，新榜单相同名次也不能沿用旧标签。 |
| [评分函数](https://github.com/jiafr1802/AI4Bus/blob/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6/src/sg_product_research/model.py#L45-L99) 采用固定币种假设、税率和六项权重。[证据条件](https://github.com/jiafr1802/AI4Bus/blob/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6/src/sg_product_research/research.py#L90-L112) 只认可 SG 的商品及评论，且要求社媒。 | 同数量的模拟记录从 SG 改成 MY 后，商品、评论不再计数。纯搜索模式也会因缺社媒而卡住。市场、证据要求、费用和期限应由场景提供。 |
| [证据合并](https://github.com/jiafr1802/AI4Bus/blob/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6/src/sg_product_research/research.py#L64-L88) 以来源等字段识别同一条记录，较新值会更新旧值。本次用同一来源 ID 构造三个日期，只保留了最新一条。 | 增加只追加的观察历史，再单独生成最新视图。区分商品身份和观察时间，避免将同一 SKU 多天复查虚增为多家竞品。 |
| [现有研究门槛](https://github.com/jiafr1802/AI4Bus/blob/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6/src/sg_product_research/research.py#L141-L144) 只会把缺证据的 TEST 降为 WATCH。 | 新证据应能修正相关估计。例如正式报价更新到岸成本，差评更新兼容性风险；缺数据与已知表现差分别处理。 |

### 现有评分法的压力测试

按[原项目提出的方法](https://github.com/jiafr1802/AI4Bus/blob/0b68bf8c4b06de9b1e8e6bbaa9f676badc09ffd6/docs/methodology.md#L106-L113)，分别将六项权重乘 0.8 或 1.2，再归一化，穷举 64 种端点组合。输入分、成本、阈值和风险参数保持不变。

| 原排名 | 原分 | 64 种组合的分数范围 | WATCH 次数 | DROP 次数 |
|---|---:|---:|---:|---:|
| 1 | 65.42 | 61.57–68.56 | 64 | 0 |
| 2 | 54.96 | 53.05–56.88 | 31 | 33 |
| 3 | 54.01 | 51.59–56.43 | 11 | 53 |

前三名次序在 64 组中一致。仅将第二名的手填内容适配分从 70 改为 71，其他值不变，原模型便从 54.96 分的 DROP 改为 55.05 分的 WATCH。**排序稳定与行动稳定要分开评估。** 组合次数不代表概率。这组实验只检验规则行为，无法证明预测收益有效。

## 三、最值得做的五个研究实验

### 1. 从不同入口发现候选，能找到多少新机会

给定同一目标人群和调研预算，分别从销量榜、评论里的未满足需求、已有供应能力出发，独立生成候选。每条候选附一条可验证的需求证据和一条可能推翻它的证据。将结果混排，隐藏提案来源，由两人独立判断是否满足已定义的用户任务和经营条件。

记录每小时新增的有效方案、重复率、不同入口的增量覆盖，以及后来通过验证的比例。没有完整市场全集时，只报告相对于合并候选池的覆盖率。

### 2. 不同行业能否共用同一套“可比”判断

把需求相关度与交易单位匹配拆开。第一层区分直接满足、替代、互补、无关。第二层只对需要比价的候选检查规格、数量、单位、交付条件，允许输出“信息不足”。参照 [Amazon ESCI](https://www.amazon.science/code-and-datasets/shopping-queries-dataset-a-large-scale-esci-benchmark-for-improving-product-search) 的查询与商品关系分类，SKU 是否相同需另行标注。

立即可做的基线是标题关键词规则。再比较加入规格结构化抽取、图片或人工复核后，错误合并率、漏配率、拒答率和单条核验时间怎样变化。训练与评估按商品家族及卖家隔离，防止同一家商品变体被当成新样本。

### 3. 哪些信号换渠道后仍然有用

区分市场上的需求、团队可以触达的需求和最后能留下的贡献。对搜索渠道记录查询意图、曝光、点击、转化和获客成本；对内容渠道记录可重复触达、素材投入和成交；对批发渠道记录合格询价、成交、最低订量与回款。每个渠道只启用与当次目标有关的证据。

对比三种方法：当前固定权重、完全分场景规则、共享指标并按场景校准。先在同场景用过去预测未来，再留出整个新品类或新渠道。先换一个维度，才能解释失效原因。对跨场景验证可参考 [DomainBed 的实验设计](https://arxiv.org/abs/2007.01434)，该研究不提供商业选品效果保证。

### 4. 数据稀少时，模型能否建议更便宜的下一步

同一候选先给出可解释的盈亏边界。简化的期限贡献等于预计售出件数乘单件贡献，再扣本次新增固定投入与滞销净损失。单件贡献须包含卖家优惠、到岸成本、履约、平台费、获客和预期售后，避免重复扣费。现金占用另列，并设置可承受的损失上限。

- 连较乐观的可实现情景都过不了底线，暂停并记录原因。
- 保守情景仍过线，且关键风险已确认，可以进入小试评估。
- 区间跨过底线，找到会让决策翻转的变量，优先安排最便宜且能缩小该变量不确定性的动作。未知的必要资质应先核实。

举例而言，若最高可接受到岸成本为 5，而现有估计在 3 到 8 之间，先拿同规格报价。若到岸成本已经锁定在 3，而获客成本才决定盈亏，再去测渠道。没有可信结果分布时，先用边界与成本排序。积累结果后再估算一条额外信息的预期价值。

比较固定采集清单与这种动态顺序。两组使用相同的最终核验标准，比较每个形成结论的候选花费、耗时和独立复核后的判断错误数。低成本但误删好机会的策略不能获胜。

### 5. 怎样知道系统比人挑得更好

在同一个场景、同一个时点、同一批可行方案上，冻结人工选择、简单销量排序、当前评分法和新版模型的前 K 名。所有方法共享同样的硬约束、预算和数据截点。固定候选池用来比排序，开放候选池用来比较发现与排序的总效果。

| 阶段 | 评价什么 | 不能下的结论 |
|---|---|---|
| 尚无经营结果 | 同预算下的有效候选数、错误匹配率、人工时间、关键未知项数量 | 无法证明推荐能赚钱 |
| 有后续市场观察 | 后续普通周的需求变化、供给是否仍可获得、报价或成本估计误差 | 竞品表现不能替代自己的成交 |
| 有自营试验 | 同预算的实际总贡献、亏损额、现金占用天数、达到预设目标的比例 | 未试商品不能当作失败或零销量 |

只测模型挑中的商品会遗漏被错过的机会。预算和授权允许时，在已通过基本约束的候选里随机抽取少量对照，记录进入试验的概率。若只有选择性历史记录，明确哪些结果无法比较，不给未选方案补造收益。可参考[含资源约束的离线策略评估](https://proceedings.mlr.press/v151/kallus22a.html)。

## 四、建议第一轮只做一个能判断去留的实验

**假设**　面对新品类，场景化规则能在相同人工核验时间内，找到更多有明确需求依据、可对齐报价且符合当前经营条件的候选，同时不增加关键错配。

1. 先拿两组已有样本测试实体识别和观察历史。保留原始筛选决定，但由独立人员复核可比关系，允许标为未知。
2. 冻结一版共用接口和评分基线。另选团队真正关心的第三个场景，优先只换品类，保持市场、渠道和预算不变。新场景的评估结果不参与调参。
3. 预先约定每种方法能花多少时间、返回几个候选和核验标准。盲审同一批候选，对每个判断保留引用和拒答理由。对原规则无法输入的候选单列未覆盖比例。
4. 若新版只增加返回数量，却产生更多错误同款或增加核验总成本，回到召回与匹配环节。若核验效率提升，才继续做后续需求和经营效果验证。
5. 下一轮只换渠道或市场。只有跨多个独立场景重复观察到收益，才能逐步扩大适用范围。

### 最小数据接口

| 记录 | 建议字段 | 用途 |
|---|---|---|
| 场景 | context_id、目标、市场、人群、渠道、能力、预算、时间窗、限制 | 决定比较对象与成功条件 |
| 候选 | offer_id、需求、商品家族、规格、计量单位、供应方案、来源 | 记录可实际提供的方案 |
| 观察 | observation_id、实体 ID、observed_at、available_at、指标定义、数值、缺失原因、来源 | 只追加，按当时已知数据回放 |
| 决策 | decision_id、context_id、候选池版本、决策时间、模型版本、建议、实际选择及理由、选择概率（如有） | 区分模型建议和人的实际操作 |
| 结果 | decision_id、offer_id、观察期、曝光、订单、成本、退款、库存、实际贡献、结果成熟日 | 关联后验结果，未到期保留未知 |

先保留原评分函数作为可比较的基线。新增场景配置、观察历史和决策结果记录后，再评估是否值得引入学习排序、分层模型或动态分配实验预算。

---

<details>
<summary>附录　离线复核六项权重的 64 种组合</summary>

以下片段已用上方提交的公开候选和评分代码复核。以仓库根目录为当前目录，使用 Python 3.10 或更高版本执行。只读本地文件，不调用外部 API。输出为评分阶段结果，尚未应用证据降级规则。

```python
from pathlib import Path
from itertools import product
import sys
sys.path.insert(0, str(Path("src").resolve()))
from sg_product_research.cli import load_candidates
from sg_product_research.model import GST_RATE, score_candidate

pool = [c for _, c in load_candidates(Path("data/candidates.csv"))]
base = (.25, .15, .25, .15, .10, .10)

def score(c, weights):
    gross = c.retail_price_sgd
    net = gross / (1 + GST_RATE)
    cost = (c.supplier_cost_cny + c.freight_cny) / c.cny_per_sgd
    fees = gross * (c.platform_fee_rate + c.ad_cost_rate + c.return_loss_rate)
    margin = (net - cost - fees) / net
    metrics = (c.demand_score, c.trend_score, min(100, max(0, margin / .4 * 100)),
               c.logistics_score, c.competition_score, c.content_fit_score)
    points = sum(w * x for w, x in zip(weights, metrics)) / sum(weights)
    adjusted = points * (.70 + .003 * c.evidence_confidence)
    return max(0, min(100, adjusted - 4 * c.compliance_risk - 6 * c.ip_risk))

for c in pool:
    assert round(score(c, base), 2) == score_candidate(c).score
combinations = [tuple(a * b for a, b in zip(base, factors))
                for factors in product((.8, 1.2), repeat=6)]
def top3(w):
    return tuple(c.product_id for c in sorted(
        pool, key=lambda x: score(x, w), reverse=True)[:3])
print("Same top 3:", sum(top3(w) == top3(base) for w in combinations))
for c in pool:
    if score_candidate(c).decision == "BLOCK":
        continue
    values = [score(c, w) for w in combinations]
    print(c.product_id, round(min(values), 2), round(max(values), 2),
          "WATCH", sum(55 <= s < 70 for s in values),
          "TEST before evidence gate", sum(s >= 70 for s in values))
```

</details>
