# QuantLab · 具体因子全量目录

> 共收录 1031 条经 100% KaTeX 校验的原子级具体因子（按底层数据频率分组）。

## 按数据频率导航

- **逐笔 / Tick**：249 条
- **分钟频 (1m~30m)**：198 条
- **小时频 (1h~4h)**：87 条
- **日频 (Daily)**：411 条
- **周频 (Weekly)**：44 条
- **月频 (Monthly)**：36 条
- **季频 / 事件 / 其他**：6 条

## 逐笔 / Tick（249 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 50笔波动率状态 | 商品期货 / CTA | `Vol_t=std(last 50 tick returns)` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 2 | 5分钟盘口不平衡 | 商品期货 / CTA | `Ibook=Σ_s(Vbid_{i,s}−Vask_{i,s})/V_{i,t}` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 3 | Alpha互信息系数 Mutual information coefficient | A股 / 股票 / 商品期货 / CTA | `MIC_{ij,t}=I(\alpha_i;\alpha_j)` | Alpha互信息系数能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 4 | Alpha信息系数 Information coefficient | A股 / 股票 / 商品期货 / CTA | `IC=Corr(a,b)` | Alpha信息系数能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 5 | Alpha协同评分 Synergy score | A股 / 股票 / 商品期货 / CTA | `S(F)=\sum_i IC_i-\eta\sum_{i\\ne j}MIC_{ij}` | Alpha协同评分能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 6 | Alpha组合权重 Alpha combination weights | A股 / 股票 / 商品期货 / CTA | `w=\operatorname{softmax}(u)` | Alpha组合权重能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 7 | CRIX收益相关性 Return correlation to CRIX | 通用 / 跨资产 | `\rho(r, r_{\mathrm{CRIX}})` | CRIX收益相关性能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 8 | DOM 买卖差 | 通用 / 跨资产 | `ΔDOM=BidSize-AskSize` | 盘口可见买量减卖量，衡量即时供需倾斜。 |
| 9 | DOM 流动性地图 | 通用 / 跨资产 | `L(p,t)=Σ displayed_size(p,t)` | 按价格和时间聚合盘口挂单，识别流动性墙和支撑阻力。 |
| 10 | DPIN_base_total_std因子 | A股 / 股票 | `DPIN_{base_total_std} = std(DPIN_{base})` | 当市场被某一方向的知情资金强势主导时，DPIN_base_total_std因子的数值会显著放大，指示出强烈的非对称交易行为。 |
| 11 | DPIN_big_am_std因子 | A股 / 股票 | `DPIN_{big_am_std} = \sigma\left(\left\{DPIN_{big}(t) \mid t \in [09:30, 10:00]\right\}\right)` | 当市场被某一方向的知情资金强势主导时，DPIN_big_am_std因子的数值会显著放大，指示出强烈的非对称交易行为。 |
| 12 | DPIN_small_am_mean因子 | A股 / 股票 | `DPIN_{small_am_mean} = \frac{1}{N} \sum_{i=1}^{N} \mathbb{I}(\text{成交量} \leq \text{全天5分钟成交量中位数}) \cdot \text{主` | 当收益率小于0时，认为下跌是由非知情交易的流动性冲击造成，此时的“主买”行为代表了知情交易者的反转套利；反之，收益率大于0时，此时的“主卖”行为代表知情交易。 |
| 13 | EMA偏离度 EMA deviation | A股 / 股票 / 商品期货 / CTA | `D_t=P_t-EMA_{w,t},\quad EMA_{w,t}=\alpha P_t+(1-\alpha)EMA_{w,t-1},\quad \alpha=\frac{2}{w+1}` | EMA偏离度能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 14 | JSR2_drop 跳跃累计值因子 | A股 / 股票 | `\text{JSR2\_drop} = \sum_{i=1}^{N} \mathbb{I}(\text{跳跃订单}) \cdot \frac{\text{跳跃订单成交额}}{\text{总成交额}}` | 股价跳跃可以反映信息冲击，JSR2_drop因子通过统计有跳跃的订单的成交额相对该股票的所有成交额的占比信息，结合跳跃的相对大小值，捕捉股价跳跃带来的收益特征。 |
| 15 | L3 冰山补单率 | 通用 / 跨资产 | `IR=V_replenish/V_executed` | 成交后同价位快速补单量占成交量比例，持续高值提示冰山隐藏流动性。 |
| 16 | L3 订单生命周期 | 通用 / 跨资产 | `life=t_cancel-t_add` | 逐笔订单从挂单到撤单的存续时间，短生命周期反映虚假流动性。 |
| 17 | L3 队列优先级 | 通用 / 跨资产 | `Q_rank=Σ ahead_size` | 按价格优先、时间优先累计前方委托量，估计成交等待。 |
| 18 | Level-2 委买委卖不平衡 | 通用 / 跨资产 | `OBI=(B-A)/(B+A)` | 以盘口买卖委托量构造[-1,1]不平衡因子，正值表示买方深度更强。 |
| 19 | Level-2 逐笔主动方向 | 通用 / 跨资产 | `signed_trade=+v(买盘成交),-v(卖盘成交)` | 逐笔成交按主动买卖方向赋符号，聚合得到订单流方向。 |
| 20 | Level2三维成交图像因子 | A股 / 股票 | `\operatorname{ViT}(X_{t-L+1:t})` | Level2三维成交图像因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 21 | Level2主动成交占比因子 | A股 / 股票 | `\frac{V^{\mathrm{buy,act}}_t}{V^{\mathrm{buy,act}}_t+V^{\mathrm{sell,act}}_t+\varepsilon}` | Level2主动成交占比因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 22 | Level2买卖盘熵因子 | A股 / 股票 | `-\sum_{k=1}^{K}p_{k,t}\ln p_{k,t}` | Level2买卖盘熵因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 23 | Level2撤单压力因子 | A股 / 股票 | `\frac{C^{\mathrm{sell}}_t-C^{\mathrm{buy}}_t}{C^{\mathrm{sell}}_t+C^{\mathrm{buy}}_t+\varepsilon}` | Level2撤单压力因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 24 | Level2盘口不平衡因子 | A股 / 股票 | `\frac{\sum_{k=1}^{5}B_{k,t}-\sum_{k=1}^{5}A_{k,t}}{\sum_{k=1}^{5}B_{k,t}+\sum_{k=1}^{5}A_{k,t}+\varepsilon}` | Level2盘口不平衡因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 25 | OU均值回复冲击因子 | A股 / 股票 / 商品期货 / CTA | `dX_t=-\theta(X_t-\mu)dt+\sigma dL_t` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 26 | PAR-FM动作门控 PAR-FM action gate | 通用 / 跨资产 | `g(a)=\mathbf{1}_{a\ne0}` | PAR-FM动作门控能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 27 | SCI持续性比率 SCI persistence ratio | 通用 / 跨资产 | `PR(t,w)=\frac{\|\bar z_t-\bar z_{t-w}\|}{\sum_{j=0}^{w-1}\|z_{t-j}-z_{t-j-1}\|}` | SCI持续性比率能够压缩1m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 28 | SCI订单流集中度 SCI flow concentration | 通用 / 跨资产 | `HHI_{flow}=\sum_i s_i^2` | SCI订单流集中度能够压缩1m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 29 | SDSH事件强度因子 | A股 / 股票 / 商品期货 / CTA | `\lambda_t^e=f^e(S_{t-})\left(\mu_e+\sum_{e'\in E}\int_0^t\phi_{e,e'}(t-u)\,dS_u^{e'}\right)` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 30 | Samuelson期限波动效应 Samuelson volatility effect | 通用 / 跨资产 | `\sigma(T)\uparrow T` | Samuelson期限波动效应能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 31 | VPIN_vol因子 | A股 / 股票 | `VPIN = \frac{\sum_{i=1}^{n} (V_{buy,i} - V_{sell,i})}{\sum_{i=1}^{n} (V_{buy,i} + V_{sell,i})}` | VPIN_vol因子捕捉知情交易者通过集中交易导致的买卖订单流不平衡，这种不平衡反映了知情交易者的交易行为。 |
| 32 | VWAP相对中间价偏离因子 | 通用 / 跨资产 | `\text{VWAP-to-mid deviation} = \text{VWAP} - \text{mid} \quad \text{where} \quad \text{VWAP} = \frac{\sum_{i=1` | VWAP-to-mid deviations 的预测能力来源于买卖盘加权平均价格与中间价的偏离，这种偏离反映了市场中的短期压力和微结构的反转。 |
| 33 | XBID交易制度状态指标 XBID regime indicator | 通用 / 跨资产 | `\mathbf{1}_{\mathrm{XBID}}` | XBID交易制度状态指标能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 34 | 一级盘口不平衡因子 | A股 / 股票 / 商品期货 / CTA | `L^{I1}_t=\frac{Q^{bid}_{1,t}-Q^{ask}_{1,t}}{Q^{bid}_{1,t}+Q^{ask}_{1,t}+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验一级盘口不平衡因子对后续收益、波动或流动性状态的解释能力。 |
| 35 | 下午时段撤单占比 | A股 / 股票 | `V_{afternoon} / V_{total}` | 下午时段撤单占比高的股票可能反映出市场参与者在该时段内频繁撤单，表明市场情绪较为谨慎或不确定性较高。 |
| 36 | 不平衡指标维度因子 | A股 / 股票 | `L_t = \begin{cases}   \frac{1}{N} \sum_{i=1}^{N} V_{t,i} & \text{绝对值降频} \   \frac{\sum_{i=1}^{N} V_{t,i} - \mu` | 流动性冲击事件中的不平衡指标能够捕捉市场参与者的行为偏差，导致流动性冲击事件发生后，市场参与者跟随交易的行为。 |
| 37 | 中间价跳变因子（Mid-price Move） | A股 / 股票 / 商品期货 / CTA | `\Delta m_t=\frac{1}{2}(p_t^a-p_t^b)-\frac{1}{2}(p_{t-}^a-p_{t-}^b)` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 38 | 主买-主卖成交额 | ETF / 基金 | `\text{主买-主卖成交额} = \sum_{i=1}^{n} (\text{主买成交额}_i - \text{主卖成交额}_i)` | 主买与主卖成交额的差值能够反映市场资金流的买卖方向差异，当主买成交额大于主卖成交额时，预期标的在日度周期呈正向收益特征。 |
| 39 | 主笔羊群效应因子 | A股 / 股票 | `L_i = \begin{cases} \text{订单量} & \text{若订单量大于当日该股所有买入或卖出挂单量的百分之九十分位数} \\ \text{价格变动} & \text{若价格变动大于当日该股所有成交价格` | 流动性冲击事件发生后，市场参与者会跟随大单交易，导致羊群效应。 |
| 40 | 买单算法交易撤单占比因子 | A股 / 股票 | `\frac{\text{买单算法交易撤单笔数}}{\text{全部买单撤单笔数}}` | 算法交易撤单行为越活跃的股票，预期收益率也越高。若买入方向上的算法撤单占比高，则机构投资者建仓意愿强烈，表明其对该股票持有积极态度。 |
| 41 | 买卖三档影响 | 商品期货 / CTA | `失衡程度 = \frac{\text{买一订单量} - \text{卖一订单量}}{\text{买一订单量} + \text{卖一订单量}}` | 买卖三档订单的失衡程度能够有效预测价格的即时变化。 |
| 42 | 买卖价差基点因子 | A股 / 股票 / 商品期货 / CTA | `L^{spread}_t=10^4\frac{a_t-b_t}{(a_t+b_t)/2+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验买卖价差基点因子对后续收益、波动或流动性状态的解释能力。 |
| 43 | 买卖价差自激强度因子（Bid-Ask Spread） | 通用 / 跨资产 | `S = \text{max}(B) - \text{min}(A)` | Wider bid-ask spreads are associated with diminished predictability and higher adverse se… |
| 44 | 买卖价差跳变因子（Spread Jump） | A股 / 股票 / 商品期货 / CTA | `S_t=S_0+\sum_{k=1}^{K}k\,S_t^{+k}-\sum_{k=1}^{K}k\,S_t^{-k}` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 45 | 买卖盘异向跳价因子 | 通用 / 跨资产 | `\frac{\Delta tick^{bid}_t-\Delta tick^{ask}_t}{\Delta tick^{bid}_t+\Delta tick^{ask}_t+1}_{29}` | 买卖盘异向跳价因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 46 | 买方tick尺度因子 | 通用 / 跨资产 | `\frac{tick^{bid}_t}{P_t}_{30}` | 买方tick尺度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 47 | 五分钱倍数集中度因子 | 通用 / 跨资产 | `\frac{1}{K}\sum_{k=1}^{K}p_{5k\delta}` | 五分钱倍数集中度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 48 | 五档累计盘口不平衡因子 | A股 / 股票 / 商品期货 / CTA | `L^{I5}_t=\frac{\sum_{i=1}^{5}Q^{bid}_{i,t}-\sum_{i=1}^{5}Q^{ask}_{i,t}}{\sum_{i=1}^{5}Q^{bid}_{i,t}+\sum_{i=1}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验五档累计盘口不平衡因子对后续收益、波动或流动性状态的解释能力。 |
| 49 | 交割时限紧迫度 Time-to-delivery urgency | 通用 / 跨资产 | `s_{2,t}=\operatorname{value}(x_t)` | 交割时限紧迫度能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 50 | 交易强度因子（TI） | A股 / 股票 / 商品期货 / CTA | `\mathrm{TI}_k=\sum_n\omega_n` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 51 | 交易持续时间 | A股 / 股票 | `d_i = t_i - t_{i-1}` | 交易持续时间较短时，市场活跃度较高，交易频繁，价格波动较大；交易持续时间较长时，市场相对平静，价格波动较小。 |
| 52 | 交易时间样条 Trading-time spline | 通用 / 跨资产 | `s_{76,t}=\operatorname{value}(x_t)` | 交易时间样条能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 53 | 交易者日内预测能力 Trader forecasting ability | 通用 / 跨资产 | `FA_i=\mathrm{Corr}(\hat r_{i,r})` | 交易者日内预测能力能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 54 | 代理类型比例因子 | 通用 / 跨资产 | `\frac{n_{round,t}}{n_{all,t}}_{40}` | 代理类型比例因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 55 | 价差半衰速度因子 | 通用 / 跨资产 | `\frac{S_{t+1}-S_t}{S_t}_{20}` | 价差半衰速度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 56 | 价格冲击分解因子（Price Decomposition） | A股 / 股票 / 商品期货 / CTA | `P_t=P_0+\bar\kappa Z_t+R_t` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 57 | 价格冲击系数 Price-impact coefficient | A股 / 股票 / 商品期货 / CTA | `s_{38,t}=\operatorname{value}(x_t)` | 价格冲击系数能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 58 | 价格动量 Price momentum | A股 / 股票 / 商品期货 / CTA | `MOM_{w,t}=\ln(P_t)-\ln(P_{t-w})=\ln\left(\frac{P_t}{P_{t-w}}\right)` | 价格动量能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 59 | 价格响应比率因子（Response Ratio） | A股 / 股票 / 商品期货 / CTA | `R_h=\frac{\mathbb E[\Delta\log P_{t,t+h}]}{\sqrt{\operatorname{Var}(\Delta\log P_{t,t+h})}}` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 60 | 价格效率偏离因子 | 通用 / 跨资产 | `\frac{\|P_t-\mathbb{E}[P_t\|I_{t-1}]\|}{P_t}_{74}` | 价格效率偏离因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 61 | 价格标准化偏离 Price z-score | A股 / 股票 / 商品期货 / CTA | `(p_t-\mu_p)/\sigma_p` | 价格标准化偏离能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 62 | 价格跳跃可信度 Price-jump credibility | 通用 / 跨资产 | `C_{jump}=P\times F\times(1-HHI)` | 价格跳跃可信度能够压缩1m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 63 | 价格随机微分方程因子（Price SDE） | A股 / 股票 / 商品期货 / CTA | `d\log P_t=(r+X_t)dt+\sigma_PdW_t` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 64 | 价量交互项 Price-volume interaction | A股 / 股票 / 商品期货 / CTA | `(close-open)\\thetaimes volume` | 价量交互项能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 65 | 低波主笔参与度因子 | 通用 / 跨资产 | `\frac{N_{3,t}^{\mathrm{lowSD}}}{N_{3,t}^{\mathrm{all}}}\left(1-\sigma_{3,t}\right)` | 低波主笔参与度因子能够将来源文档中的低波笔数、总笔数、波动率信息转化为可回测信号。 |
| 66 | 信息不对称差分因子 | 通用 / 跨资产 | `\|p^{buy}_t-p^{sell}_t\|_{79}` | 信息不对称差分因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 67 | 偏离报价补充强度因子 | 通用 / 跨资产 | `\frac{R_t}{D_t+1}_{19}` | 偏离报价补充强度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 68 | 公式化Alpha短期收益 Formulaic alpha return | A股 / 股票 / 商品期货 / CTA | `\alpha_t=f(OHLCV_{t-\tau:t})` | 公式化Alpha短期收益能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 69 | 共享噪声配对响应 Shared-noise paired response | 通用 / 跨资产 | `\epsilon^{(1)}=\epsilon^{(2)}` | 共享噪声配对响应能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 70 | 关键交易成本阈值因子 | 通用 / 跨资产 | `\frac{c_t}{c^*}_{82}` | 关键交易成本阈值因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 71 | 内部成交占比因子 | 通用 / 跨资产 | `\frac{V^{internal}_t}{V^{total}_t}_{64}` | 内部成交占比因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 72 | 冲击累计响应因子 | 通用 / 跨资产 | `\frac{1}{K+1}\sum_{k=0}^{K}g_k^2` | 冲击累计响应因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 73 | 冲击衰减核加权流因子 | 通用 / 跨资产 | `\frac{1}{K+1}\sum_{k=0}^{K}g_k` | 冲击衰减核加权流因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 74 | 冲击衰减核因子（Decay Kernel） | A股 / 股票 / 商品期货 / CTA | `G(\tau)=\left(1+\tau/\tau_0\right)^{-\gamma}` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 75 | 凸衰减斜率因子 | 通用 / 跨资产 | `\\frac{g_{k+1}-g_k}{g_k+1}_{83}` | 凸衰减斜率因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 76 | 分钟收持平因子 | A股 / 股票 | `\text{收持平} = \frac{\text{收盘价} - \text{开盘价}}{\text{开盘价}}` | 该因子捕捉高频交易中的价格稳定性和波动性，预期在价格稳定时产生正向收益特征。 |
| 77 | 到达顺序时间优先级 Arrival-order time priority | 通用 / 跨资产 | `priority_i<priority_j\iff t_i<t_j` | 到达顺序时间优先级能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 78 | 前后五十笔委托方向差因子 | 通用 / 跨资产 | `\frac{\sum_{j=1}^{50} b_{4,t-j}-\sum_{j=1}^{50}b_{4,t+j}}{\sum_{j=1}^{50}\|b_{4,t-j}\|+\sum_{j=1}^{50}\|b_{4,t` | 前后五十笔委托方向差因子能够将来源文档中的前序方向、后序方向、平滑项信息转化为可回测信号。 |
| 79 | 加权失衡 | A股 / 股票 / 海外股票 / 期货 | `\text{加权失衡} = \frac{\sum_{i=1}^{n} q_i(b) - \sum_{i=1}^{n} q_i(a)}{\sum_{i=1}^{n} q_i(b) + \sum_{i=1}^{n} q_i(` | 当市场盘口失衡时，加权失衡指标能够有效预测填单时机，从而提高交易质量。 |
| 80 | 动态波动状态因子 | 通用 / 跨资产 | `\frac{\sigma_t}{\bar\sigma_{20,t}}_{39}` | 动态波动状态因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 81 | 匹配仓位盈亏 Matched-position P&L | 通用 / 跨资产 | `P\&L=p_{\mathrm{exit}}-p_{\mathrm{entry}}` | 匹配仓位盈亏能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 82 | 单笔成交回归截距因子 | 通用 / 跨资产 | `y = \alpha + \beta x + \epsilon` | 单笔成交回归截距因子剥离大盘系统性波动影响，提纯出标的内生交易规模信号，预期标的在日度周期呈正向收益特征。 |
| 83 | 卖方tick尺度因子 | 通用 / 跨资产 | `\frac{tick^{ask}_t}{P_t}_{31}` | 卖方tick尺度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 84 | 双边tick不对称因子 | 通用 / 跨资产 | `\frac{tick^{bid}_t-tick^{ask}_t}{tick^{bid}_t+tick^{ask}_t}_{32}` | 双边tick不对称因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 85 | 因子合成预期收益 Factor synthesis return | A股 / 股票 / 商品期货 / CTA | `\widehat r_{t+1}=\sum_i\beta_i\alpha_{i,t}` | 因子合成预期收益能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 86 | 固定窗口法订单聚集识别 | A股 / 股票 | `\text{若某10秒窗口内的订单量大于当日所有10秒窗口订单量的90\%分位数，则标记为聚集事件}` | 当订单量在固定窗口内高于全局90%分位数时，预期该标的在该时间段内呈高活跃度特征。 |
| 87 | 基于Level 2数据的股价跳跃波动率因子 | A股 / 股票 | `RJV_t = \sum_{i=1}^{N_t} \left( \log \left( \frac{p_i}{p_{i-1}} \right) - \log \left( \frac{p_{i-1}}{p_{i-2}} ` | 股价跳跃波动率因子捕捉股价跳跃事件，反映了市场中的跳跃性变化，预期在跳跃事件发生时，股价将出现显著的波动。 |
| 88 | 基线活跃度增长率 Increasing baseline activity | 通用 / 跨资产 | `d\mu(t)/dt>0` | 基线活跃度增长率能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 89 | 外汇买卖报价距离因子 | 通用 / 跨资产 | `\frac{A_t-B_t}{M_t}_{63}` | 外汇买卖报价距离因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 90 | 外汇做市库存偏离因子 | 通用 / 跨资产 | `\frac{I_t-I^*_t}{I^*_t+1}_{62}` | 外汇做市库存偏离因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 91 | 外汇内部流动性覆盖因子 | 通用 / 跨资产 | `\frac{L^{internal}_t}{L^{external}_t+1}_{61}` | 外汇内部流动性覆盖因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 92 | 大宗订单方向因子（Metaorder Sign） | A股 / 股票 / 商品期货 / CTA | `\epsilon\in\{-1,+1\}` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 93 | 太阳能发电预测 Solar forecast | 通用 / 跨资产 | `s_{77,t}=\operatorname{value}(x_t)` | 太阳能发电预测能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 94 | 对数订单流不平衡因子（log-OFI） | A股 / 股票 / 商品期货 / CTA | `\mathrm{logOFI}=\sum_n \operatorname{sign}(e_n)\log(1+\|e_n\|)` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 95 | 局部价格整合速度因子 | 通用 / 跨资产 | `\frac{\Delta e_t}{e_t}_{72}` | 局部价格整合速度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 96 | 平均中间价变化 | 通用 / 跨资产 | `\langle r_{mid} \rangle := E_{trades} \Delta p_{mid}(t_{trade})` | 市场订单驱动的中间价变化与相对tick大小成反比，大tick资产的中间价变化基本恒定为1/2 tick，而小tick资产的中间价变化则与相对tick大小呈幂律关系。 |
| 97 | 平方根冲击诊断因子 | A股 / 股票 / 商品期货 / CTA | `\log M_j=a+b\log V_j+\varepsilon_j` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 98 | 平方根市场冲击因子（Square-root Impact） | A股 / 股票 / 商品期货 / CTA | `I(V)=Y\sigma\sqrt{V/V_D}` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 99 | 开盘撤单占比因子 | A股 / 股票 | `\text{OpenCancelRatio}_{i,t} = \frac{C_{i,t}^{\text{open}}}{C_{i,t}^{\text{total}}}, \quad F_{i,t} = \text{ZSc` | 开盘时段的高频撤单行为反映了市场参与者在开盘时的交易意图和情绪，高撤单占比可能预示着市场参与者对开盘价格的不确定性。 |
| 100 | 微价格偏离因子 | A股 / 股票 / 商品期货 / CTA | `L^{micro}_t=\frac{a_tQ^{bid}_t+b_tQ^{ask}_t}{Q^{bid}_t+Q^{ask}_t+\epsilon}-\frac{a_t+b_t}{2}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验微价格偏离因子对后续收益、波动或流动性状态的解释能力。 |
| 101 | 微观价格加权中间价因子 | 通用 / 跨资产 | `\frac{P^{ask}_{98,t}V^{bid}_{98,t}+P^{bid}_{98,t}V^{ask}_{98,t}}{V^{bid}_{98,t}+V^{ask}_{98,t}+\epsilon_{98}}` | 微观价格加权中间价因子能够将来源文档中的卖一价、买一价、买量信息转化为可回测信号。 |
| 102 | 微观流动性缺口因子 | A股 / 股票 | `\frac{D^{\mathrm{sell}}_t-D^{\mathrm{buy}}_t}{V_t+\varepsilon}` | 微观流动性缺口因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 103 | 微观结构与量价研究指标（Cancel Size / Queue） | A股 / 股票 / 海外股票 / 期货 | `\text{Cancel Size / Queue} = \frac{\text{Cancel Size}}{\text{Queue Size}}` | 当取消订单大小与队列大小的比值较高时，表明取消订单位于队列的较前位置，反之则位于较后位置。 |
| 104 | 微观结构噪声特征 Microstructure noise signature | 通用 / 跨资产 | `RV(\Delta)=\sum_k r_{k,\Delta}^2` | 微观结构噪声特征能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 105 | 微观结构尺度归一化成交量因子 | 通用 / 跨资产 | `\frac{V_t}{\sqrt{\Delta t}}_{9}` | 微观结构尺度归一化成交量因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 106 | 微观结构趋势反馈检验 | 商品期货 / CTA | `Ibook/Itrade on volume-weighted 5-minute bars and regress normalized returns on imbalance` | Construct causal trend portfolios, compute book/trade imbalance and volatility-normalized… |
| 107 | 德国国债期货市场活跃度因子 | 债券 / 利率 | `Q^{7}_t=\log(1+Volume_t)-\log(1+OpenInterest_t)` | 把成交量和未平仓量取对数后作差，刻画当日换手相对存量仓位的活跃程度，适用于事件驱动的流动性筛选。 |
| 108 | 德国国债期货盘口价差压力因子 | 债券 / 利率 | `Q^{4}_t=\frac{Ask_t-Bid_t}{(Ask_t+Bid_t)/2}` | 用最优卖价与买价的相对差值衡量盘口即时交易成本，价差扩大预示微观结构恶化和后续收益承压。 |
| 109 | 德国国债期货订单到达间隔因子 | 债券 / 利率 | `Q^{3}_t=\operatorname{median}_{i\in W_t}(\tau_i-\tau_{i-1})` | 从订单时间戳提取滚动窗口内的中位到达间隔，间隔缩短代表交易活动加速和盘口拥挤。 |
| 110 | 德国国债期货订单流现实度因子 | 债券 / 利率 | `Q^{8}_t=\frac{\|\widehat{ACF}_{sim,t}-\widehat{ACF}_{real,t}\|}{1+\|\widehat{ACF}_{real,t}\|}` | 比较模拟市场与真实盘口订单流自相关的归一化偏差，作为微观结构现实度指标和模型筛选因子。 |
| 111 | 德国国债期货订单流自相关因子 | 债券 / 利率 | `Q^{2}_t=\operatorname{Corr}(\Delta OF_t,\Delta OF_{t-1})` | 按买卖方向标记的订单流变化计算一阶自相关，正值表示连续同向订单聚集，适合识别短线价格延续。 |
| 112 | 德国国债期货订单簿深度不平衡因子 | 债券 / 利率 | `Q^{5}_t=\frac{\sum_{l=1}^{L}V^{bid}_{l,t}-\sum_{l=1}^{L}V^{ask}_{l,t}}{\sum_{l=1}^{L}V^{bid}_{l,t}+\sum_{l=1}^` | 在买卖两侧前L档累计限价量后计算深度不平衡，正值代表买方支撑更强并可能带来下一笔价格上行。 |
| 113 | 德国国债期货订单规模尾部因子 | 债券 / 利率 | `Q^{1}_t=-\log\!\left(1-F_{size,t}(q_{0.99})\right)` | 用逐笔订单规模分布的99%分位尾部概率衡量德国国债期货的大单冲击，尾部越厚代表流动性承压和价格跳跃风险越高。 |
| 114 | 德国国债期货限价单撤单冲击因子 | 债券 / 利率 | `Q^{6}_t=\frac{Cancel^{bid}_t-Cancel^{ask}_t}{Add^{bid}_t+Add^{ask}_t+\epsilon}` | 将买卖撤单差除以同期新增限价单规模，识别盘口流动性撤出方向，极端值对应短时冲击风险。 |
| 115 | 总加权成交量 | A股 / 股票 / 海外股票 / 期货 | `\log(1 + \tilde{Q}(b) + \tilde{Q}(a))` | 总加权成交量因子通过衡量买卖盘口的加权成交量，捕捉了市场深度和流动性变化，从而预测最佳填单时机。 |
| 116 | 情绪指标回落速度因子 | A股 / 股票 | `\Delta E_t=E_t-E_{t-1}` | 情绪指标回落速度因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 117 | 成交方向熵因子 | 通用 / 跨资产 | `-\sum_{d=1}^{2}p_{d,t}p_{d,t}` | 成交方向熵因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 118 | 成交量幂指数因子 | A股 / 股票 / 商品期货 / CTA | `f(q)=q^{\delta}` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 119 | 成交量点预测 Volume point forecast | 通用 / 跨资产 | `\hat V_{t+h}=E[V_{t+h}\|\mathcal F_t]` | 成交量点预测能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 120 | 成交量维度流动性冲击事件因子 | A股 / 股票 | `第一步：\text{提取每日交易数据中的成交量字段，并设定未来窗口为固定笔数或固定时间。} 第二步：\text{计算未来窗口内成交量的统计量，如总成交量、单笔成交量等。} 第三步：\text{将统计量降频为日度因子值，通` | 流动性冲击事件发生后，市场参与者会跟随交易，导致成交量较大的交易事件后，市场反应会表现出羊群效应。 |
| 121 | 成交量预测不确定度 Volume forecast uncertainty | 通用 / 跨资产 | `s_{t+h}=\sqrt{Var(V_{t+h}\|\mathcal F_t)}` | 成交量预测不确定度能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 122 | 成交额稳定度 Amount stability | A股 / 股票 / 商品期货 / CTA | `-\operatorname{std}(amount)` | 成交额稳定度能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 123 | 执行策略单位冲击因子 | 通用 / 跨资产 | `\frac{\|\Delta P_t\|}{Q_t}_{10}` | 执行策略单位冲击因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 124 | 执行轨迹成本 Execution trajectory cost | 通用 / 跨资产 | `C=\sum_t q_t p_t` | 执行轨迹成本能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 125 | 报价补充延迟因子 | 通用 / 跨资产 | `\frac{\tau^{refill}_t-\tau^{quote}_t}{\tau^{quote}_t}_{17}` | 报价补充延迟因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 126 | 拆单强度 Order-splitting intensity | 通用 / 跨资产 | `N_{\mathrm{child}}/Q` | 拆单强度能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 127 | 挂单入队时长因子（Time Since Joining） | 海外股票 / 期货 | `\text{Time Since Joining} = t_j` | 订单加入时间越长，其在队列中的位置越靠后，从而影响其成交概率。 |
| 128 | 挂单超大单卖出笔数 | ETF / 基金 | `\text{超大单卖出笔数} = \sum_{i=1}^{N} \mathbb{I}(\text{笔数} > \text{超大单阈值})` | 高频交易中的超大单卖出挂单笔数可以反映市场资金流出的强度，预期该因子在ETF轮动策略中有正向收益特征。 |
| 129 | 指数衰减冲击核因子 | A股 / 股票 / 商品期货 / CTA | `\phi_{e,e'}(t)=\sum_{l=1}^{L}\alpha_{e,e'}^l\beta_l e^{-\beta_l t}` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 130 | 撤单率因子 | A股 / 股票 | `F_{i,t}^{(W)} = \frac{\sum_{\tau=t-W+1}^{t} U_{i,\tau}}{\sum_{\tau=t-W+1}^{t} D_{i,\tau}}, \quad W \in \{5, 10` | 高频数据中的撤单行为反映了交易执行方式的差异，通过统计特定存续时长附近的集中撤单数量与整体撤单数量的比值，可以刻画机构交易的活跃程度。 |
| 131 | 收益率最低5%分钟线类因子 | 通用 / 跨资产 | `R_{\text{low5\%}} = \frac{1}{N} \sum_{i=1}^{N} r_i \mathbb{I}(r_i \leq r_{\text{quantile5\%}})` | 收益率最低5%分钟线类因子捕捉市场中的低成交量或低波动率时段，预期在这些时段内标的资产将呈现正向收益特征。 |
| 132 | 收益预测信号（Forecast） | A股 / 股票 / 商品期货 / CTA | `\widehat S_{t+h}=\mathbb E[S_{t+h}\mid\mathcal F_t]` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 133 | 无动作漂移 No-action drift | 通用 / 跨资产 | `D_0=E[\|Y(a=0)-Y_0\|]=0` | 无动作漂移能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 134 | 日内买卖价差 Intraday spread | 通用 / 跨资产 | `p^{sell}_t-p^{buy}_t` | 日内买卖价差能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 135 | 日内价格区间 Price range | A股 / 股票 / 商品期货 / CTA | `s_{59,t}=\operatorname{value}(x_t)` | 日内价格区间能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 136 | 日内收益率 Intraday return | 通用 / 跨资产 | `r_t=\ln(P_t/P_{t-1})` | 日内收益率能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 137 | 时变信号可信度指数 Time-varying SCI | 通用 / 跨资产 | `SCI_t(w)=P_t(w)^\alpha F_t(w)^{1-\alpha}` | 时变信号可信度指数能够压缩1m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 138 | 时序标准化后的资金流指标 | ETF / 基金 | `\text{标准化后的资金流指标} = \frac{\text{每日的“挂单超大单卖出笔数”} - \text{过去5个交易日的均值}}{\text{过去5个交易日的标准差}}` | 该因子捕捉ETF内头部股票是否相对对头部股票出现了更多的超大单卖出挂单，预期该因子在ETF轮动策略中有较高的预测能力。 |
| 139 | 有限买卖价差因子 | 通用 / 跨资产 | `\\frac{A_t-B_t}{1}_{18}` | 有限买卖价差因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 140 | 期权盘口操纵不对称因子 | 股指期货 / 期权 | `\frac{Q^{bid}_t-Q^{ask}_t}{Q^{bid}_t+Q^{ask}_t}_{59}` | 期权盘口操纵不对称因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 141 | 期货盘口买卖价差冲击因子 | 商品期货 / CTA | `\frac{A_{17,t}-B_{17,t}}{M_{17,t}}\cdot\frac{V_{17,t}}{\operatorname{median}_{20}(V_{17})+\epsilon_{17}}` | 期货盘口买卖价差冲击因子能够将来源文档中的卖一价、买一价、中间价信息转化为可回测信号。 |
| 142 | 期货隐含交易成本因子 | 商品期货 / CTA | `\frac{2\left(P^{ask}_{19,t}-P^{bid}_{19,t}\right)}{P^{ask}_{19,t}+P^{bid}_{19,t}}+\lambda_{19}\frac{1}{D_{19,t` | 期货隐含交易成本因子能够将来源文档中的卖价、买价、盘口深度信息转化为可回测信号。 |
| 143 | 标记跳跃强度 Marked jump intensity | A股 / 股票 / 商品期货 / CTA | `s_{43,t}=\operatorname{value}(x_t)` | 标记跳跃强度能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 144 | 正面情绪占比 Positive sentiment ratio | A股 / 股票 / 商品期货 / CTA | `s_{56,t}=\operatorname{value}(x_t)` | 正面情绪占比能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 145 | 波动率周期性 Volatility periodicity | 通用 / 跨资产 | `\mathrm{Vol}_t=\sqrt{\sum_{i=1}^n r_{t,i}^2}` | 波动率周期性能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 146 | 流动性代理成交量 Liquidity proxy volume | 通用 / 跨资产 | `s_{15,t}=\operatorname{value}(x_t)` | 流动性代理成交量能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 147 | 流动性供给强度 Liquidity-provision intensity | 通用 / 跨资产 | `I_{LP}=N_{\mathrm{passive}}/N_{\mathrm{exec}}` | 流动性供给强度能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 148 | 流动性冲击下主笔羊群效应因子 | A股 / 股票 | `L_i = \begin{cases}   \frac{1}{N} \sum_{j=1}^{N} \left\| V_{ij} - \bar{V}_i \right\| & \text{绝对值降频} \   \frac{` | 流动性冲击事件发生后，市场参与者倾向于跟随交易，导致价格和成交量的异常变化。 |
| 149 | 深度加权盘口不平衡因子 | A股 / 股票 / 商品期货 / CTA | `L^{Iw}_t=\frac{\sum_{i=1}^{5}w_iQ^{bid}_{i,t}-\sum_{i=1}^{5}w_iQ^{ask}_{i,t}}{\sum_iw_i(Q^{bid}_{i,t}+Q^{ask}_` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验深度加权盘口不平衡因子对后续收益、波动或流动性状态的解释能力。 |
| 150 | 滚动内在价值 Rolling intrinsic value | 通用 / 跨资产 | `\max_q\sum_t p_tq_t` | 滚动内在价值能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 151 | 滞后价格 Lagged price | 通用 / 跨资产 | `s_{74,t}=\operatorname{value}(x_t)` | 滞后价格能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 152 | 滞后价格绝对值 Absolute lagged price | 通用 / 跨资产 | `s_{75,t}=\operatorname{value}(x_t)` | 滞后价格绝对值能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 153 | 激进买单跳跃不平衡因子 | A股 / 股票 / 商品期货 / CTA | `J^{abuy}_{i,t}=\frac{N^{aggr\ buy}_{i,t}-N^{aggr\ sell}_{i,t}}{N^{aggr\ buy}_{i,t}+N^{aggr\ sell}_{i,t}+\epsil` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验激进买单跳跃不平衡因子对后续收益、波动或流动性状态的解释能力。 |
| 154 | 激进挂单跳跃强度因子 | A股 / 股票 / 商品期货 / CTA | `J^{aggr}_{i,t}=N^{aggressive\ orders}_{i,t}/\Delta t` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验激进挂单跳跃强度因子对后续收益、波动或流动性状态的解释能力。 |
| 155 | 特殊撤单占比因子 | A股 / 股票 | `spec_share = \frac{spec_count}{normal_count}` | 特殊撤单占比因子捕捉了高频交易中的撤单行为，预期在特殊撤单占比高的情况下，标的资产价格可能受到较大影响。 |
| 156 | 现货价格过程 Spot price process | A股 / 股票 / 商品期货 / CTA | `S_t=S_0e^{X_t}` | 现货价格过程能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 157 | 电池荷电状态 State of charge | 通用 / 跨资产 | `s_{71,t}=\operatorname{value}(x_t)` | 电池荷电状态能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 158 | 盘口买卖量失衡因子 | 通用 / 跨资产 | `\frac{V^{bid}_{97,t}-V^{ask}_{97,t}}{V^{bid}_{97,t}+V^{ask}_{97,t}+\epsilon_{97}}` | 盘口买卖量失衡因子能够将来源文档中的买方量、卖方量、平滑项信息转化为可回测信号。 |
| 159 | 盘口价差收窄因子 | A股 / 股票 | `-\frac{\operatorname{spread}_t}{\operatorname{mid}_t}` | 盘口价差收窄因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 160 | 盘口冲击后中间价漂移因子 | 通用 / 跨资产 | `\frac{M_{100,t+1}-M_{100,t}}{\left(P^{ask}_{100,t}-P^{bid}_{100,t}\right)+\epsilon_{100}}` | 盘口冲击后中间价漂移因子能够将来源文档中的下一中间价、当前中间价、卖一价信息转化为可回测信号。 |
| 161 | 盘口多层状态熵因子 | 通用 / 跨资产 | `-\sum_{j=1}^{J}p_{j,t}p_{j,t}` | 盘口多层状态熵因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 162 | 盘口曲线失衡度因子 | 通用 / 跨资产 | `\frac{\sum_{l=1}^{10}l\left(q^{bid}_{99,l,t}-q^{ask}_{99,l,t}\right)}{\sum_{l=1}^{10}l\left(q^{bid}_{99,l,t}+q` | 盘口曲线失衡度因子能够将来源文档中的买方深度、卖方深度、档位权重信息转化为可回测信号。 |
| 163 | 盘口深度不平衡 | 通用 / 跨资产 | `DI_t=\frac{V_t^{bid}-V_t^{ask}}{V_t^{bid}+V_t^{ask}}` | 买卖盘口挂单深度差异，刻画瞬时供需不平衡。 |
| 164 | 盘口相对价差 | 通用 / 跨资产 | `Spread_t=\frac{Ask_t-Bid_t}{Mid_t}` | 以中间价归一化的最优买卖价差，反映流动性成本。 |
| 165 | 盘口队列耗损速度因子 | A股 / 股票 / 商品期货 / CTA | `L^{deplete}_t=-\frac{\Delta(Q^{bid}_{1,t}-Q^{ask}_{1,t})}{\Delta t}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验盘口队列耗损速度因子对后续收益、波动或流动性状态的解释能力。 |
| 166 | 相对tick大小 | 海外股票 / 期货 | `\epsilon := \frac{\delta}{\langle P_{\text{mid}} \rangle \times 10^{-4}}` | 相对tick大小较高的资产（大tick资产）和相对tick大小较低的资产（小tick资产）在市场微观结构特征上存在显著差异。大tick资产的bid-ask spread相对较小且… |
| 167 | 相对盘口深度概率因子 | A股 / 股票 / 商品期货 / CTA | `L^{rel}_t=\Pr(\Delta mid_{t+1}>0\mid (p_i-mid)/mid,d_i)` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验相对盘口深度概率因子对后续收益、波动或流动性状态的解释能力。 |
| 168 | 相对订单簿表示 (Relative Order Book Representation) | A股 / 股票 / 海外股票 / 期货 | `\text{Rrel} = \frac{\text{Buy Queue Share}}{\text{Sell Queue Share}}` | 相对订单簿表示 (Relative Order Book Representation) 能够通过标准化订单簿深度和队列份额，使得不同股票和市场条件下的预测模型能够更好地泛化。 |
| 169 | 知情交易者占比 Informed-trader fraction | A股 / 股票 / 商品期货 / CTA | `s_{40,t}=\operatorname{value}(x_t)` | 知情交易者占比能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 170 | 短周期价格偏离 Short-horizon dislocation | A股 / 股票 / 商品期货 / CTA | `Z_t=\frac{P_t-EMA_w(P_t)}{EMA_w(\|P_t-EMA_w(P_t)\|)+\varepsilon}` | 短周期价格偏离能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 171 | 短周期均值回归 Mean-reversion factor | A股 / 股票 / 商品期货 / CTA | `s_{65,t}=\operatorname{value}(x_t)` | 短周期均值回归能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 172 | 短周期趋势差 Trend factor | A股 / 股票 / 商品期货 / CTA | `T_t=EMA_{w_1,t}(P)-EMA_{w_2,t}(P),\quad EMA_{w,t}=\alpha P_t+(1-\alpha)EMA_{w,t-1}` | 短周期趋势差能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 173 | 算法交易撤单数占比因子 | A股 / 股票 | `ACCR = \frac{\text{算法交易撤单笔数}}{\text{全部撤单笔数}}` | 算法交易撤单数占比因子捕捉了机构交易行为，通过识别特定时间点的撤单笔数，预期标的在日度周期呈正向收益特征。 |
| 174 | 算法交易撤单量占比因子 | A股 / 股票 | `\text{ACVR} = \frac{\text{算法交易撤单量}}{\text{全部撤单量}}` | 算法交易撤单量占比高表明机构投资者的参与度高，预期未来收益较好。 |
| 175 | 粗糙核函数 Rough kernel | A股 / 股票 / 商品期货 / CTA | `s_{46,t}=\operatorname{value}(x_t)` | 粗糙核函数能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 176 | 粗糙波动方差过程 Variance process | A股 / 股票 / 商品期货 / CTA | `s_{44,t}=\operatorname{value}(x_t)` | 粗糙波动方差过程能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 177 | 累计订单流因果 | 通用 / 跨资产 | `CFO_t = \sum_{i=1}^{N_t} F_i` | 累积主动压力作为供求的因果变量，持续上升预示价格抬高。 |
| 178 | 经典一档订单流不平衡因子（OFI） | A股 / 股票 / 商品期货 / CTA | `\text{Order Flow Imbalance} = \text{Buy Orders} - \text{Sell Orders}` | Order flow imbalance captures liquidity-taking pressure and adverse selection risk, leadi… |
| 179 | 缓存成交量一致性 Cached volume consistency | 通用 / 跨资产 | `V_{cache}=\sum_i q_i` | 缓存成交量一致性能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 180 | 网络收益相关性因子 | 通用 / 跨资产 | `\frac{\operatorname{Cov}(r_{i,r,j})}{\sigma_i\sigma_j}_{68}` | 网络收益相关性因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 181 | 网络边权时间衰减因子 | 通用 / 跨资产 | `w_{ij,t}e^{-\lambda\Delta t}_{67}` | 网络边权时间衰减因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 182 | 耐心执行型聪明钱因子 | 通用 / 跨资产 | `S_t = \text{单笔收益率} \times \text{成交量} \\ Q = \sum_{i \in \text{大单参与时刻}} S_t(i)` | 耐心执行型聪明钱因子捕捉那些不追求短期价格冲击、而以较大规模耐心执行的交易行为，这些交易行为背后的信息含量可能并不低。 |
| 183 | 被动成交次数 Passive execution count | 通用 / 跨资产 | `N_{\mathrm{passive}}\in\{0,1,2\}` | 被动成交次数能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 184 | 被动成交毒性概率因子 | A股 / 股票 / 商品期货 / CTA | `L^{tox}_t=\Pr(adverse\ fill_{t+h}=1\mid fill_{t,LOB,t})` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验被动成交毒性概率因子对后续收益、波动或流动性状态的解释能力。 |
| 185 | 被动订单市场冲击因子（Passive Impact） | A股 / 股票 / 商品期货 / CTA | `R_t=\int_0^t\kappa(Z_{s-})\,dN_s` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 186 | 被动限价单冲击传播核因子（Propagator Kernel） | A股 / 股票 / 商品期货 / CTA | `P_t=P_0+\sum_{s<t}G(t-s)\,\epsilon_s f(q_s)+\eta_t` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 187 | 规模条件事件强度因子 | A股 / 股票 / 商品期货 / CTA | `\lambda_{e,s}(q_t)=\lambda_e(q_t)\,p(s\mid e,q_t)` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 188 | 订单ID唯一性 Order-ID uniqueness | 通用 / 跨资产 | `\mathrm{unique}(id\mid price)` | 订单ID唯一性能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 189 | 订单不平衡预测 | 通用 / 跨资产 | `I=(V_bid-V_ask)/(V_bid+V_ask)` | 盘口深度不平衡作为短期价格方向特征。 |
| 190 | 订单事件强度因子（Event Intensity） | A股 / 股票 / 商品期货 / CTA | `\lambda_e(q_t)=\lambda_e^{(0)}(q_t)` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 191 | 订单到达强度因子 | 通用 / 跨资产 | `\frac{N_t}{\Delta t}_{11}` | 订单到达强度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 192 | 订单尺寸尾部因子 | 通用 / 跨资产 | `\frac{Q_{0.95,t}}{Q_{0.5,t}}_{23}` | 订单尺寸尾部因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 193 | 订单方向条件概率因子 | 通用 / 跨资产 | `Pr(Y_{t+1}=1\mid X_t=1)_{78}` | 订单方向条件概率因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 194 | 订单流不平衡价格响应因子 | A股 / 股票 / 商品期货 / CTA | `\Delta P_k=\alpha+\beta\,\mathrm{OFI}_k+\varepsilon_k` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 195 | 订单流不平衡冲击因子（OFI Shock） | A股 / 股票 / 商品期货 / CTA | `I_k=\sum_{n=N(t_{k-1})+1}^{N(t_k)}e_n` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 196 | 订单流不平衡因子（OFI） | A股 / 股票 / 商品期货 / CTA | `L^{OFI}_t=\Delta B^{add}_t-\Delta B^{cancel}_t-\Delta A^{add}_t+\Delta A^{cancel}_t` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验订单流不平衡因子（OFI）对后续收益、波动或流动性状态的解释能力。 |
| 197 | 订单流净压力 | 通用 / 跨资产 | `F=V_buy^aggr-V_sell^aggr` | 主动买入量减主动卖出量，正值代表买方冲击占优。 |
| 198 | 订单流努力-结果背离 | 通用 / 跨资产 | `D=\|F\|/(\|ΔP\|+ε)` | 压力很大但价格不动表示吸收或隐藏静态力，可作为反转/风险信号。 |
| 199 | 订单流吸收 | 通用 / 跨资产 | `A=V_aggr/(\|ΔP\|+ε)` | 主动成交量大而价格变化小，表示被动方吸收，预示突破失败概率上升。 |
| 200 | 订单流敏感度 Order-flow sensitivity | A股 / 股票 / 商品期货 / CTA | `s_{39,t}=\operatorname{value}(x_t)` | 订单流敏感度能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 201 | 订单流跟随预测代理 Flow-following forecasting proxy | 通用 / 跨资产 | `\hat r_{t+h}=f(\mathrm{flow}_t)` | 订单流跟随预测代理能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 202 | 订单簿不平衡 | A股 / 股票 | `V_{\text{buy}} = \begin{cases} 1 & \text{if } \frac{\text{buy\_volume}}{\text{sell\_volume}} \geq 3 \\ 0 & \te` | 当买方或卖方的订单量显著高于对方时，表明市场存在不平衡。这种不平衡通常出现在价格水平之间存在300%的差异时，或当一个价格水平的交易量至少是相邻价格水平的三倍时。 |
| 203 | 订单簿极端失衡 | 通用 / 跨资产 | `\text{OBI}_{i,t} = \frac{V_{i,t}^{\text{bid}} - V_{i,t}^{\text{ask}}}{V_{i,t}^{\text{bid}} + V_{i,t}^{\text{as` | 当市场在整数关口或关键价位出现大量挂单时，表明市场买卖力量的极端失衡，这种失衡通常预示着市场的转折点或趋势的延续。 |
| 204 | 订单簿深度不对称因子 | 通用 / 跨资产 | `\frac{\sum_{l=1}^{5}q^{bid}_{18,l,t}-\sum_{l=1}^{5}q^{ask}_{18,l,t}}{\sum_{l=1}^{5}(q^{bid}_{18,l,t}+q^{ask}_{` | 订单簿深度不对称因子能够将来源文档中的买方深度、卖方深度、平滑项信息转化为可回测信号。 |
| 205 | 订单簿深度成本 Order-book depth cost | 通用 / 跨资产 | `\sum_{k=1}^{K} q_k(p_k-p_0)` | 订单簿深度成本能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 206 | 订单规模信号 Order-size signal | A股 / 股票 / 商品期货 / CTA | `s_{41,t}=\operatorname{value}(x_t)` | 订单规模信号能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 207 | 订单规模匹配规则（Size Match） | A股 / 股票 / 海外股票 / 期货 | `P(\text{cancel was ahead of you}) = \frac{f(F)}{f(F) + f(B)}` | 大小匹配规则能够有效估计队列位置，捕捉订单簿中的流动性分布与交易行为。 |
| 208 | 订单队列状态因子（Queue State） | A股 / 股票 / 商品期货 / CTA | `q_t=(q_t^b,q_t^a)` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 209 | 订单队列转移因子（Queue Transition） | A股 / 股票 / 商品期货 / CTA | `q_{t+}=q_t+\Delta q(e,s)` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 210 | 贝叶斯预期价格冲击 Bayesian expected impact | A股 / 股票 / 商品期货 / CTA | `E[\Delta p\mid x]` | 贝叶斯预期价格冲击能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 211 | 负面情绪占比 Negative sentiment ratio | A股 / 股票 / 商品期货 / CTA | `s_{57,t}=\operatorname{value}(x_t)` | 负面情绪占比能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 212 | 跨产品价格影响 Cross-product price effect | 通用 / 跨资产 | `P_{d,h}=\mu_h+\sum_{h\ne h\prime}\beta_{hh\prime}P_{d,h\prime}` | 跨产品价格影响能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 213 | 跨市场成交量信号 Cross-market volume signal | 通用 / 跨资产 | `s_{11,t}=\operatorname{value}(x_t)` | 跨市场成交量信号能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 214 | 跨期价差分布因子 | A股 / 股票 / 商品期货 / CTA | `P_{cal}(S=s)=\frac{1}{T}\int_0^T\mathbf 1_{S_u=s}\,du` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 215 | 跨标的执行迁移误差因子 | 通用 / 跨资产 | `\frac{1}{K}\sum_{k=1}^{K}\|a_k-\tilde a_k\|_{12}` | 跨标的执行迁移误差因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 216 | 跳跃标记幅度 Jump mark size | A股 / 股票 / 商品期货 / CTA | `s_{45,t}=\operatorname{value}(x_t)` | 跳跃标记幅度能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 217 | 跳跃波动率因子 | A股 / 股票 | `RJV_t = \sum_{i=1}^{n} (p_t^{i+1} - p_t^i)^2 \mathbb{I}(p_t^{i+1} - p_t^i > \epsilon) + \sum_{i=1}^{n} (p_t^{i` | 股价跳跃可以反映信息冲击，跳跃波动率因子通过捕捉股价跳跃带来的波动水平，预期标的在日度周期呈正向收益特征。 |
| 218 | 跳跃累计值因子 | A股 / 股票 | `\text{跳跃累计值} = \sum_{i=1}^{n} \|\text{跳跃收益}_i\|` | 跳跃累计值因子通过累计跳跃收益的绝对值来捕捉股价跳跃的累计效应，反映市场中的信息冲击和交易行为。 |
| 219 | 近段与远段失衡方向组合 | A股 / 股票 | `\text{买卖失衡度} = \frac{\text{买方挂单量} - \text{卖方挂单量}}{\text{买方挂单量} + \text{卖方挂单量}} \text{近段失衡度} = \text{买卖失衡度} \te` | 当近段与远段失衡方向组合为近段买方占优而远段卖方占优时，预期标的在当日呈正向收益特征 |
| 220 | 近段挂单骤降 | A股 / 股票 | `当近段挂单总量低于此前30分钟中位数的30\%时，标记为该侧近段挂单骤降状态` | 当某一侧近段挂单总量低于此前30分钟中位数的30%时，预期该标的在高频交易时段呈流动性减少特征 |
| 221 | 近段极端失衡 | A股 / 股票 / 港股 / 港股通 | `\text{近段失衡度} > \text{该股过去20个交易日的95百分位} \text{或} \text{近段失衡度} < \text{该股过去20个交易日的5百分位}` | 当近段失衡度高于该股自身的95百分位或低于5百分位时，预期该股在短期内呈显著的买卖失衡特征 |
| 222 | 逐笔主动买入强度因子 | A股 / 股票 | `\frac{V^{\mathrm{buy,act}}_t}{V^{\mathrm{buy,act}}_t+V^{\mathrm{sell,act}}_t+\varepsilon}` | 逐笔主动买入强度因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 223 | 逐笔买卖方向不平衡因子 | 通用 / 跨资产 | `\frac{V^{buy}_t-V^{sell}_t}{V^{buy}_t+V^{sell}_t}_{28}` | 逐笔买卖方向不平衡因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 224 | 逐笔大单净买入占比因子 | A股 / 股票 | `\frac{V^{\mathrm{buy,big}}_t-V^{\mathrm{sell,big}}_t}{V^{\mathrm{buy,big}}_t+V^{\mathrm{sell,big}}_t+\varepsil` | 逐笔大单净买入占比因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 225 | 逐笔成交到达率因子 | 通用 / 跨资产 | `\frac{N_{[t,t+\Delta t]}}{\Delta t}_{25}` | 逐笔成交到达率因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 226 | 逐笔成交量 Traded volume | 通用 / 跨资产 | `V_t=\sum_i q_{i,t}` | 逐笔成交量能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 227 | 逐笔报价更新密度因子 | 通用 / 跨资产 | `\frac{M_t}{N_t+1}_{26}` | 逐笔报价更新密度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 228 | 逐笔时间键聚集因子 | 通用 / 跨资产 | `\frac{n_{b,t}}{n_t}_{27}` | 逐笔时间键聚集因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 229 | 遗憾规避因子 | A股 / 股票 | `\text{卖出反弹占比因子} = \frac{\text{卖出后股价反弹的次数}}{\text{总卖出次数}} \times 100\% \\ \text{卖出反弹偏离因子} = \text{卖出后股价反弹的程度} -` | 当投资者卖出后股价反弹的比例和程度较高时，预期标的在日度周期呈负向收益特征。 |
| 230 | 量价背离 Volume-price divergence | A股 / 股票 / 商品期货 / CTA | `\Delta p_t-\Delta volume_t` | 量价背离能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 231 | 链上局部成交密度因子 | 通用 / 跨资产 | `\frac{N_t}{\Delta t\,V_t+1}_{70}` | 链上局部成交密度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 232 | 链上永续价差回归因子 | 通用 / 跨资产 | `\frac{P^{perp}_t-P^{spot}_t}{P^{spot}_t}_{69}` | 链上永续价差回归因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 233 | 队列反应买卖不平衡因子 | 通用 / 跨资产 | `\frac{Q^{bid}_t-Q^{ask}_t}{Q^{bid}_t+Q^{ask}_t}_{21}` | 队列反应买卖不平衡因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 234 | 队列后方新增挂单量因子（Volume Added Behind） | A股 / 股票 / 海外股票 / 期货 | `V_{ABY} = \sum_{i=1}^{n} \mathbb{I}(t_i > t) \cdot v_i` | 当订单量在某订单之后增加时，该订单在队列中的位置会相应后移，导致交易时机与流动性分布的变化。 |
| 235 | 队列状态转移强度因子 | 通用 / 跨资产 | `\frac{N_{s\to s\prime}}{N_s}_{24}` | 队列状态转移强度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 236 | 队列订单流不平衡因子（Queue OFI） | A股 / 股票 / 商品期货 / CTA | `Q_t=\int_0^t\kappa(Z_{s-})\,dN_s^{b}-\int_0^t\kappa(Z_{s-})\,dN_s^{a}` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 237 | 队列领先比例估计因子（Fraction Ahead） | 海外股票 / 期货 | `\text{Estimated Fraction Ahead} = \frac{\text{Number of Orders Ahead}}{\text{Total Number of Orders}}` | 当订单簿中的前面订单比例较高时，交易的执行价格可能更不利。 |
| 238 | 限价单选择性因子 | 通用 / 跨资产 | `\frac{N^{informed}_t}{N^{all}_t}_{75}` | 限价单选择性因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 239 | 随机价格跳跃幅度 Random price jump size | 通用 / 跨资产 | `\Delta P_t\sim F_{\mathrm{mark}}` | 随机价格跳跃幅度能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 240 | 静态报价深度占比因子 | A股 / 股票 / 商品期货 / CTA | `L^{static}_t=\frac{\sum_s d_s\mathbf{1}_{quote\ unchanged,s}}{\sum_s d_s+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验静态报价深度占比因子对后续收益、波动或流动性状态的解释能力。 |
| 241 | 预测误差半衰因子 | 通用 / 跨资产 | `\frac{e_t-e_{t+1}}{e_t+1}_{76}` | 预测误差半衰因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 242 | 风电出力预测 Wind forecast | 通用 / 跨资产 | `s_{78,t}=\operatorname{value}(x_t)` | 风电出力预测能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 243 | 高档斜率凸性因子 | A股 / 股票 | `Slope_{abl} = \frac{\Delta V_b}{\Delta P_b}, \quad Slope_{alh} = \frac{\Delta V_s}{\Delta P_s}\\\\\text{凸性因子} ` | 当买方斜率越大，股票的需求弹性越小，买方投资者对于股票的价格敏感程度较低，则股票有更高的预期收益。对于卖方而言，斜率越小则股票的供给弹性越大，表明卖方不愿轻易降价卖出，同样对应到… |
| 244 | 高频价格聚类频率因子 | 通用 / 跨资产 | `\frac{N(P_t\bmod 5\delta=0)}{N(P_t)}_{37}` | 高频价格聚类频率因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 245 | 高频信息优势收益因子 | 通用 / 跨资产 | `\frac{\mathbb{E}[r_{t+1}\|I_t]-r_t}{\sigma_t+1}_{73}` | 高频信息优势收益因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 246 | 高频信息传输强度因子 | 通用 / 跨资产 | `\frac{I(X_t;Y_{t+1})}{H(Y_{t+1})}_{77}` | 高频信息传输强度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 247 | 高频收益网络入度因子 | 通用 / 跨资产 | `\frac{1}{N}\sum_{j=1}^{N}w_{ji,t}` | 高频收益网络入度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 248 | 高频收益网络出度因子 | 通用 / 跨资产 | `\frac{1}{N}\sum_{j=1}^{N}w_{ij,t}` | 高频收益网络出度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 249 | 高频订单簿成交顺序 | A股 / 股票 | `买卖双方挂单顺序 = \begin{cases} \text{买单} & \text{若买单先挂单} \\ \text{卖单} & \text{若卖单先挂单} \end{cases}` | 高频订单簿成交顺序因子捕捉了投资者在高频交易中的行为偏差，如订单挂单顺序和成交类型。当买卖双方挂单顺序出现特定模式时，预期标的在高频交易中呈正向收益特征。 |

## 分钟频 (1m~30m)（198 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 12个月时间序列动量因子 | A股 / 股票 / 商品期货 / CTA | `y_t = \begin{cases} \text{Corr}(r_t, r_{t-12}) & \text{if } -2 \leq x(t) \leq 2 \\ \text{sigmoid}(x(t)) & \tex` | 过去12个月的平均回报对未来回报具有预测能力，这种预测能力在不同市场和时间范围内表现出不同的非线性特征。 |
| 2 | 151策略：指数ETF日内套利 | ETF / 基金 | `z_t=\frac{(P_{ETF1,t}-P_{ETF2,t})-\mu}{\sigma}` | 151策略：指数ETF日内套利通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 3 | 15分钟CFE因子 | 通用 / 跨资产 | `CFE_{15min}(\ell)=\beta_\ell+\beta^{15min}_\ell` | 15分钟CFE因子通过公式刻画The Quarter-Hour Effect: Periodic Algorithmic Trading and Return Predictab… |
| 4 | 20日ADX趋势强度 | A股 / 股票 | `\text{ADX} = \frac{1}{20} \sum_{i=1}^{20} \text{DX}_i \\ \text{DX} = \frac{\|\text{+DI} - \text{-DI}\|}{\text{` | 当20日ADX趋势强度升高时，市场趋势强度增强，预期标的在日度周期呈正向收益特征。 |
| 5 | 20日价格乖离率 | A股 / 股票 | `\text{乖离率} = \frac{\text{当日收盘价} - \text{过去20日收盘价均值}}{\text{过去20日收盘价均值}}` | 当价格相对于过去20日均线的偏离程度升高时，表明市场趋势可能增强，适宜买入；反之，当偏离程度下降时，表明趋势减弱，适宜卖出。 |
| 6 | 20日反转因子 | A股 / 股票 | `\tilde{R}_{20,i,t} = \alpha_t + \beta_t \tilde{E}_{20,i,t} + \varepsilon_{i,t}` | 该因子捕捉收益低于路径通常水平的股票，预期这些股票在短期内将出现反转。 |
| 7 | 20日布林带 | A股 / 股票 | `当 \text{收盘价} > \text{20日均值} + 2 \times \text{20日标准差} 时，信号 = +1；当 \text{收盘价} < \text{20日均值} - 2 \times \text{20` | 当价格突破20日均值+2倍标准差时，预期标的在日度周期呈正向收益特征；当价格突破20日均值-2倍标准差时，预期标的在日度周期呈负向收益特征。 |
| 8 | 20日换手率乖离率 | A股 / 股票 | `\text{换手率乖离率} = \frac{\text{当日换手率} - \text{过去20日换手率均线}}{\text{过去20日换手率标准差}}` | 当换手率相对于过去20日的偏离程度升高时，预期标的在日度周期呈正向收益特征。 |
| 9 | 5分钟主动成交不平衡 | 商品期货 / CTA | `Itrade=Σ_s(VBIV_{i,s}−VSIV_{i,s})/V_{i,t}` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 10 | 60日换手率波动 | A股 / 股票 | `\text{换手率波动} = \sigma(\text{换手率}_{t-60,t})` | 当60日换手率波动显著放大时，预示着市场量能异动，可能预示后期行情启动，适合买入。 |
| 11 | 60日特质波动率 | A股 / 股票 | `\tilde{\sigma}_{60,i,t} = \alpha_t + \beta_t \tilde{B}_{i,t} + \epsilon_{i,t}` | 反弹幅度回归调整后的特质波动率因子能够捕捉到股票在给定反弹背景下的波动特征，从而提高因子的稳定性和有效性。 |
| 12 | ACT指标标准化后的净流入 | A股 / 股票 | `(B-S) / (B+S)` | 当股票的ACT指标标准化后的净流入指标（kurt因子）较高时，预期该股票在20个交易日的多头组合年化收益呈正向特征。 |
| 13 | Amihud非流动性冲击因子（Lambda） | A股 / 股票 | `\lambda_A = \frac{\|p_t - p_{t-1}\|}{V_t}` | 当资产的流动性较差时，单位交易量的价格冲击较大，导致价格波动加剧。 |
| 14 | ETF成分高频资金流聚合因子 | ETF / 基金 | `\sum_{k=1}^{K_5}\omega_{5,k,t}\left(F^{buy}_{5,k,t}-F^{sell}_{5,k,t}\right)` | ETF成分高频资金流聚合因子能够将来源文档中的成分权重、主买资金、主卖资金信息转化为可回测信号。 |
| 15 | ETF流动性压力价差因子 | ETF / 基金 | `\frac{Q^{ask}_{15,t}-Q^{bid}_{15,t}}{(Q^{ask}_{15,t}+Q^{bid}_{15,t})/2+\epsilon_{15}}` | ETF流动性压力价差因子能够将来源文档中的卖方报价、买方报价、稳定项信息转化为可回测信号。 |
| 16 | ETF资金流因子 | A股 / 股票 / ETF / 基金 | `\Delta Shares_{i,f,t} = Shares_{i,f,t} - Shares_{i,f,t-1} \\ Flow_{i,f,t} = \Delta Shares_{i,f,t} * Price_{i,t` | ETF资金流因子捕捉了ETF资金流对个股价格的影响，资金流入在短期内推高股价，随后价格向基本面回归。 |
| 17 | HAR日内波动率分量因子 | A股 / 股票 / 商品期货 / CTA | `D_{i,\tau}=\frac{1}{N_\tau}\sum_{t\in\tau}RV_{i,t}` | Intraday HAR includes time-of-day realized-volatility effects. |
| 18 | HAR日度实现波动率分量因子 | A股 / 股票 / 商品期货 / CTA | `RV_t^{(d)}=\frac{1}{M_d}\sum_{j=1}^{M_d}RV_{t,j}` | HAR uses daily realized-volatility lags. |
| 19 | Hawkes事件激发强度因子 | A股 / 股票 / 商品期货 / CTA | `L^{hawkes}_t=\sum_{j=1}^{M}\hat\alpha_{ij,t}\,N_{j,t}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Hawkes事件激发强度因子对后续收益、波动或流动性状态的解释能力。 |
| 20 | Hurst状态切换因子 | 通用 / 跨资产 | `\frac{H_t-H_{t-1}}{\|H_{t-1}\|+1}_{48}` | Hurst状态切换因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 21 | MACD柱状图 | A股 / 股票 | `\text{MACD柱状图} = \text{DIF} - \text{DEA}` | 当MACD柱状图为正且DIF线向上时，表明多头动能持续增强，短期趋势加速向上。 |
| 22 | MACD直方图大于0 | 海外股票 / 期货 | `histogram > 0` | MACD直方图大于0时买入，预期标的在日度周期呈正向收益特征。 |
| 23 | OHLC-only技术指标 | A股 / 股票 | `OHLC数据转化为九通道灰度图像，每个通道代表不同的技术指标或价格、成交量数据。通道(0)代表OHLC蜡烛图，通道(1)代表成交量，通道(2)至(4)捕捉趋势信息，包括SMA、ADX和MACD，通道(5)和(6)捕捉动量` | 仅使用OHLC数据构建的图像表示能够捕捉到市场中的结构性模式，这些模式对于预测未来股票收益具有经济意义。 |
| 24 | Pearson实现相关性因子 | A股 / 股票 / 商品期货 / CTA | `\hat\rho_P=\frac{\sum_{j=1}^{n}(x_j-\bar{x})(y_j-\bar{y})}{\sqrt{\sum_j(x_j-\bar{x})^2\sum_j(y_j-\bar{y})^2}}` | Classical Pearson correlation benchmark. |
| 25 | SIGN指标：高频资金流分布因子 | A股 / 股票 / 港股 / 港股通 | `\text{SIGN} = \text{sign}(B-S)` | 当SIGN指标的kurt因子值较高时，预期标的在20个交易日的多头组合年化收益呈正向特征。 |
| 26 | VVG联合激活因子 | 通用 / 跨资产 | `\mathbf{1}(R_t>q_R)\mathbf{1}(G_t>q_G)\mathbf{1}(V_t>q_V)_{36}` | VVG联合激活因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 27 | VWAP跟踪误差因子 | A股 / 股票 / 商品期货 / CTA | `\mathrm{TE}_t=\|\mathrm{VWAP}_t-\mathrm{VWAP}^{rep}_t\|` | Volume forecasts are evaluated by VWAP replication error. |
| 28 | WorldQuant Alpha#005：开盘偏离VWAP与收盘偏离惩罚因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{rank}\left(\left(\mathrm{O} - \left(\operatorname{sum}\left(\mathrm{VWAP}, 10\right) / 10\right)` | 开盘相对成交重心的位置与收盘偏离程度共同决定日内反转强度若成立，开盘偏离VWAP与收盘偏离惩罚的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 29 | WorldQuant Alpha#011：VWAP收盘偏离极值与成交量变化因子 | A股 / 股票 / 海外股票 / 期货 | `\left(\operatorname{rank}\left(\operatorname{tsmax}\left(\left(\mathrm{VWAP} - \mathrm{C}\right), 3\right)\rig` | 成交重心偏离的双向极值配合放量或缩量揭示日内价格压力若成立，VWAP收盘偏离极值与成交量变化的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 30 | WorldQuant Alpha#025：收益成交量VWAP高低差排序因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{rank}\left(\left(\left(\left(\left(-1 \cdot \mathrm{r}\right) \cdot \mathrm{ADV_{20}}\right) \cd` | 下跌收益在高流动性和成交重心约束下若伴随高点未收敛，代表可交易的反转错价若成立，收益成交量VWAP高低差排序的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 31 | WorldQuant Alpha#027：成交量VWAP相关阈值开关因子 | A股 / 股票 / 海外股票 / 期货 | `\begin{cases} -1 \cdot 1 & \text{if } 0.5 < \operatorname{rank}\left(\left(\operatorname{sum}\left(\operatorna` | 量能与成交重心同步性较强时切换到反向仓位，弱同步时保持正向若成立，成交量VWAP相关阈值开关的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 32 | WorldQuant Alpha#032：七期收盘回归与长期VWAP相关因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{scale}\left(\left(\left(\operatorname{sum}\left(\mathrm{C}, 7\right) / 7\right) - \mathrm{C}\rig` | 短期收盘偏离和长期成交重心联动同时出现时，反转信号更稳定若成立，七期收盘回归与长期VWAP相关的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 33 | WorldQuant Alpha#036：多项量价加权复合因子 | A股 / 股票 / 海外股票 / 期货 | `\left(\left(\left(\left(2.21 \cdot \operatorname{rank}\left(\operatorname{corr}\left(\left(\mathrm{C} - \mathr` | 多个独立的量价与价格形态证据经固定权重合成，减少单一信号噪声若成立，多项量价加权复合因子的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 34 | WorldQuant Alpha#041：几何中点相对VWAP偏离因子 | A股 / 股票 / 海外股票 / 期货 | `\left(\left(\mathrm{H} \cdot \mathrm{L}\right)^{0.5}\right) - \mathrm{VWAP}` | 高低端点形成的几何中点与成交重心差异刻画日内成交位置偏移若成立，几何中点相对VWAP偏离的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 35 | WorldQuant Alpha#042：VWAP收盘比值反转因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{rank}\left(\left(\mathrm{VWAP} - \mathrm{C}\right)\right) / \operatorname{rank}\left(\left(\math` | 收盘低于成交重心时反转信号增强，并用价格和归一化若成立，VWAP收盘比值反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 36 | WorldQuant Alpha#047：低价量比与高点收盘差VWAP偏离因子 | A股 / 股票 / 海外股票 / 期货 | `\left(\left(\left(\operatorname{rank}\left(\left(1 / \mathrm{C}\right)\right) \cdot \mathrm{V}\right) / \mathr` | 低价高换手且收盘靠近高点的股票与成交重心变化共同表达短期机会若成立，低价量比与高点收盘差VWAP偏离的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 37 | WorldQuant Alpha#050：成交量VWAP相关五期峰值因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{tsmax}\left(\operatorname{rank}\left(\operatorname{corr}\left(\operatorname{rank}\left(` | 量能和成交重心同步性的近期峰值反映拥挤，负号押注均值回归若成立，成交量VWAP相关五期峰值的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 38 | 一秒中间报价收益因子 | A股 / 股票 / 商品期货 / CTA | `r_t=\log m_t-\log m_{t-1}` | Mid-quote returns are computed every second from BBO data. |
| 39 | 下降收敛三角形 | A股 / 股票 | `当市场价格高点降低，且形态收敛时，定义为下降收敛三角形。具体公式如下： \begin{cases} \text{收敛三角形} & \text{当高点降低且形态收敛} \\ \text{非收敛三角形} & \text{否则` | 当市场形成高点降低的收敛三角形时，表明交易者在多次抄底中越来越早的止盈，体现了卖压的强大。这种形态通常出现在市场区间内消化抛压的阶段，预示着市场需要通过时间消化前期筹码和估值压力。 |
| 40 | 个股收益截面离散度 | A股 / 股票 | `s_{t} = \sigma\left(\left\{r_{i,t-20}^{20} \mid i \in \text{全市场个股}\right\}\right)` | 个股收益截面离散度越高，说明市场越好做，因为个股收益的离散程度越大，意味着市场中的机会更多，因子捕捉收益的能力更强。 |
| 41 | 临界减速预警因子（Critical Slowing） | A股 / 股票 | `R_t = \frac{\text{sd}_N(r_i)^2}{\text{sd}_{3N}(r_i)^2}, \quad \Delta A_t = A_t - A_{t-q}, \quad A_t = \frac{d}` | 当市场波动率变化从快速转为慢速时，表明市场正在减速，此时市场可能处于某种稳定或平衡状态，预期标的在日度周期呈正向收益特征。 |
| 42 | 事件前跳跃变化因子 | A股 / 股票 / 商品期货 / CTA | `J^{pre}_{i,t}=\bar j_{cluster,t}-j_{t^-}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验事件前跳跃变化因子对后续收益、波动或流动性状态的解释能力。 |
| 43 | 五分钟动量扩散因子 | 通用 / 跨资产 | `\frac{M_t-M_{t-1}}{M_{t-1}+1}_{42}` | 五分钟动量扩散因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 44 | 五分钟动量摩擦后收益因子 | 通用 / 跨资产 | `(C_t-O_t)\operatorname{sign}(C_t-O_t)-2f_{16}` | 五分钟动量摩擦后收益因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 45 | 五分钟反转强度因子 | 通用 / 跨资产 | `-\frac{r_t r_{t-1}}{\|r_{t-1}\|+1}_{43}` | 五分钟反转强度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 46 | 五分钟开收动量因子 | 通用 / 跨资产 | `\frac{C_t-O_t}{O_t}_{13}` | 五分钟开收动量因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 47 | 五分钟成交量冲击因子 | 通用 / 跨资产 | `\frac{V_t-\bar V_{20,t}}{\sigma(V_{20,t})}_{15}` | 五分钟成交量冲击因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 48 | 五分钟羊群同步度因子 | 通用 / 跨资产 | `\frac{1}{N}\sum_{i=1}^{N}\mathbf{1}(s_{i,t}=\bar s_t)_{41}` | 五分钟羊群同步度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 49 | 五分钟首半小时异常收益因子 | 通用 / 跨资产 | `\frac{P_{30,t}-P_{0,t}}{P_{0,t}}_{33}` | 五分钟首半小时异常收益因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 50 | 五分钟高低区间波动因子 | 通用 / 跨资产 | `\frac{H_t-L_t}{C_t}_{14}` | 五分钟高低区间波动因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 51 | 交易频率不平衡率因子 | A股 / 股票 / 商品期货 / CTA | `\mathrm{TIR}_t=\frac{N^{buy}_t-N^{sell}_t}{N^{buy}_t+N^{sell}_t}` | Trade frequency imbalance uses active buy/sell counts. |
| 52 | 交易频率自适应因子 | A股 / 股票 / 商品期货 / CTA | `\lambda_t=\frac{N_t}{\Delta t}` | Transaction frequency conditions the adaptive granularity gate. |
| 53 | 信号翻转频率因子 | 通用 / 跨资产 | `\frac{1}{T-1}\sum_{t=2}^{T}\mathbf{1}(s_t\ne s_{t-1})_{52}` | 信号翻转频率因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 54 | 净流入占比指标 | A股 / 股票 / 港股 / 港股通 | `(B-S) / amount` | 当净流入占比指标较高时，预期标的在高频交易中呈正收益特征。 |
| 55 | 净流入指标：高频资金流分布因子 | A股 / 股票 / 港股 / 港股通 | `\text{NetFlow}_{i,m} = B_{i,m} - S_{i,m}, \quad M_{i,t} = \text{Stat}_{20d}\!\left(\text{NetFlow}_{i,m}\right)` | 当股票的分钟资金流买入金额大于卖出金额时（即净流入指标为正），预期该股票在接下来的20个交易日内的涨跌幅将呈正向特征。 |
| 56 | 分钟价格区间突破因子 | A股 / 股票 | `\frac{C_t-\max_{j=1}^{w}C_{t-j}}{\operatorname{ATR}_w+\varepsilon}` | 分钟价格区间突破因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 57 | 分钟成交量加速度因子 | A股 / 股票 | `\Delta^2\ln(1+V_t)` | 分钟成交量加速度因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 58 | 分钟成交额偏度因子 | A股 / 股票 | `\operatorname{skew}\left(\{x_{t-j}\}_{j=0}^{w-1}\right)` | 分钟成交额偏度因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 59 | 分钟资金流偏度因子 | A股 / 股票 | `\operatorname{skew}\left(\{r_{t-j}\}_{j=0}^{w-1}\right)` | 分钟资金流偏度因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 60 | 分钟量价一致性因子 | A股 / 股票 | `\operatorname{sign}(r_t)\operatorname{sign}(\Delta\ln V_t)` | 分钟量价一致性因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 61 | 前低支撑 | A股 / 股票 | `\text{前低支撑} = \mathbb{I}(\text{当前价格} \geq \text{前低点})` | 当价格在前低点获得支撑时，市场将出现反弹或反转。 |
| 62 | 动量策略Q值因子 | 通用 / 跨资产 | `\max_a Q_t(s_{t,a})_{46}` | 动量策略Q值因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 63 | 北向资金持有变化 | A股 / 股票 | `\Delta NH = NH_t - NH_{t-60}` | 外资的边际变化能够反映外资的动态流向，外资的动态流向往往具有较高的参考与预测价值。 |
| 64 | 半年内季节性收益因子（Half-Year Seasonality） | 商品期货 / CTA / 债券 / 利率 | `\text{Kernel regression estimate:} \hat{s}(t) = \frac{\sum_{j=1}^{T} \kappa_b(x_k(j) - x_k(t)) s_k(j)}{\sum_{j` | 该因子捕捉不同市场在特定日期的季节性效应，特别是在能源和农业市场，通过核回归模型估计半年内日的响应函数，预期在特定日期获得正向收益。 |
| 65 | 单位成交量冲击收益因子 | 通用 / 跨资产 | `\frac{\Delta p_{1,t}}{v_{1,t}+\epsilon_{1}}` | 单位成交量冲击收益因子能够将来源文档中的价格、成交量、稳定项信息转化为可回测信号。 |
| 66 | 反弹动量因子 | A股 / 股票 | `\text{反弹动量} = \frac{\text{当日收盘价} - \text{前20日最低价}}{\text{前20日最高价} - \text{前20日最低价}}` | 反弹动量因子捕捉底部反弹日的市场信号，预期在底部反弹日之后，个股的反弹动量将呈现正向收益特征。 |
| 67 | 吸收率（Absorption Ratio） | A股 / 股票 | `\frac{\sum_{i=1}^{K} \sigma_{Ei}^2}{\sum_{j=1}^{N} \sigma_{Aj}^2}` | 吸收率（Absorption Ratio，AR）通过主成分分析刻画市场系统性风险集中度，反映行业之间风险共振的程度。高吸收率提示市场脆弱性上升，低吸收率则意味着风险来源相对分散。 |
| 68 | 周度短期反转策略（WSTR） | A股 / 股票 | `- (P_t/P_{t-5} - 1)` | The WSTR signal captures the tendency of stocks to reverse their recent price trends over… |
| 69 | 均值回复Q值因子 | 通用 / 跨资产 | `-\min_a Q_t(s_{t,a})_{47}` | 均值回复Q值因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 70 | 复合ETF因子 | A股 / 股票 / ETF / 基金 | `CompositeFactor_{i,t} = rank(EOC_{i,t}) + rank^{-1}(FF_{i,t}) + rank^{-1}(FP_{i,t})` | 该因子捕捉资金流和流动性压力的均值回复特性，预期在资金流出多、流动性压力大的个股上，未来收益表现可能更好。 |
| 71 | 多头时序注意力权重因子 | A股 / 股票 / 商品期货 / CTA | `\alpha_{t,j}=\operatorname{softmax}_j(q_t^\top k_j/\sqrt{d_k})` | AGA uses multi-head attention to weight temporal features. |
| 72 | 多档位订单流不平衡因子 | A股 / 股票 / 商品期货 / CTA | `OFI_t^{(n)}=\Delta V^{bid}_{t,n}-\Delta V^{ask}_{t,n}` | Multi-level OFI extends imbalance beyond the best quote. |
| 73 | 大跳跃成交额占比因子（JLA） | A股 / 股票 / 商品期货 / CTA | `J^{JLA}_{i,t}=\frac{\sum_k A_{i,t,k}\mathbf{1}_{large}}{\sum_k A_{i,t,k}+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验大跳跃成交额占比因子（JLA）对后续收益、波动或流动性状态的解释能力。 |
| 74 | 大跳跃正负相对值因子（SRLJV） | A股 / 股票 / 商品期货 / CTA | `J^{SRLJV}_{i,t}=\frac{J^{RLJVP}_{i,t}-J^{RLJVN}_{i,t}}{J^{RLJVP}_{i,t}+J^{RLJVN}_{i,t}+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验大跳跃正负相对值因子（SRLJV）对后续收益、波动或流动性状态的解释能力。 |
| 75 | 大跳跃累计收益因子（JLR） | A股 / 股票 / 商品期货 / CTA | `J^{JLR}_{i,t}=\sum_{k=1}^{n_t}\Delta p^{jump}_{i,t,k}\mathbf{1}_{\|\Delta p\|>q_{0.95}}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验大跳跃累计收益因子（JLR）对后续收益、波动或流动性状态的解释能力。 |
| 76 | 子采样象限相关性因子 | A股 / 股票 / 商品期货 / CTA | `\hat\rho_{QS}=\frac{1}{S}\sum_{s=1}^{S}\hat\rho_Q^{(s)}` | Subsampling improves efficiency while retaining robustness. |
| 77 | 宏观高频状态切换因子 | A股 / 股票 | `\Pr(S_t=1\mid X_{1:t})` | 宏观高频状态切换因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 78 | 实现效用因子 | A股 / 股票 / 商品期货 / CTA | `\mathrm{RU}_t=\mathbb E_t[R_{t+1}]-\frac{\gamma}{2}\operatorname{Var}_t(R_{t+1})` | Utility-based evaluation gauges economic value of volatility forecasts. |
| 79 | 实现波动率因子 | A股 / 股票 / 商品期货 / CTA | `\mathrm{RV}_{i,t}^{(h)}=\sqrt{\sum_{j=1}^{M}r_{i,t,j}^2}` | Realized volatility proxies latent integrated volatility. |
| 80 | 实现贝塔因子 | A股 / 股票 / 商品期货 / CTA | `\hat\beta_t=\frac{\widehat{\operatorname{Cov}}_t(R_{i,R,m})}{\widehat{\operatorname{Var}}_t(R_m)}` | Intraday market beta decomposes into correlation and relative volatility. |
| 81 | 小跳跃成交额占比因子（JSA） | A股 / 股票 / 商品期货 / CTA | `J^{JSA}_{i,t}=\frac{\sum_k A_{i,t,k}\mathbf{1}_{small}}{\sum_k A_{i,t,k}+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小跳跃成交额占比因子（JSA）对后续收益、波动或流动性状态的解释能力。 |
| 82 | 尾盘收结溢价因子 | 商品期货 / CTA | `\begin{cases} S = \tanh\left(\frac{\text{EMA}_{10}(\text{CVS})}{\sigma_{60}(\text{CVS})}\right) \\ L = \frac{\` | 尾盘价格相对于日内均价的偏离度可以反映市场参与者在尾盘阶段的行为偏差，预期在尾盘阶段价格异动较大的品种上表现较好。 |
| 83 | 局部实现波动率自适应因子 | A股 / 股票 / 商品期货 / CTA | `\sigma_t=\sqrt{\frac{1}{w-1}\sum_{i=0}^{w-1}(x_{t-i}-\bar{x}_t)^2}` | Local volatility is an adaptation signal for granularity. |
| 84 | 局部日内因子：成交量修正动量因子 | A股 / 股票 | `Intraday_part1 = mean(𝑟1', 𝑟6', 𝑟2', 𝑟3', 𝑟4') Intraday_part2 = mean(𝑟5', 𝑟14', 𝑟11', 𝑟12', 𝑟7', 𝑟8') Intraday` | 日内换手率较高的局部日内因子具有更强的选股能力，因为高换手率下的日内收益更可能受到成交量的确认和增强。 |
| 85 | 局部隔夜因子 | A股 / 股票 | `第一步：\text{提取每只股票过去20个交易日的隔夜收益} \{\gamma_t\}_{t=1}^{20} \text{和隔夜换手率} \{V_t\}_{t=1}^{20}. 第二步：\text{将隔夜收益} \{\g` | 隔夜换手率较高的股票隔夜收益较高，表明隔夜信息的提前泄露较少，知情交易者的占比相对较高，对应的局部因子表现为动量。 |
| 86 | 布林带 | A股 / 股票 / ETF / 基金 | `\text{布林带中间线} = \text{MA}(\text{收盘价}, n) \\ \text{布林带上轨} = \text{MA}(\text{收盘价}, n) + k \cdot \sigma(\text{收盘价` | 布林带通过计算股价的标准差来衡量价格趋势的强度，当股价远离布林带的中间线时，表明趋势较强；当股价靠近中间线时，表明趋势较弱。 |
| 87 | 年内季节性收益因子（Day-of-Year） | A股 / 股票 / 商品期货 / CTA | `\text{sk}(t) = \sum_{j=1}^{T} \frac{\kappa_b(x_k(j) - x_k(t))}{\sum_{i=1}^{T} \kappa_b(x_k(i) - x_k(t))} \cdot` | 年内日季节性因子通过核回归模型估计其响应函数，捕捉不同资产类别在特定日期的季节性收益模式 |
| 88 | 库存比风险特征因子 | A股 / 股票 / 商品期货 / CTA | `\mathrm{IR}_t=\frac{I_t}{I^{max}}` | Inventory risk is included in the market-making reward design. |
| 89 | 开盘至10点15收益 | A股 / 股票 / ETF / 基金 | `R_{\text{开盘至10点15}} = P_{\text{10点15}} - P_{\text{开盘}}` | 开盘至10点15的收益能够有效预测日内剩余时间的价格走向，当开盘收益为正时，日内剩余时间价格通常会上涨；当开盘收益为负时，日内剩余时间价格通常会下跌。 |
| 90 | 强平成交强度因子 | A股 / 股票 / 商品期货 / CTA | `P^{liqint}_t=\frac{L^{long}_t+L^{short}_t}{DollarVolume_t+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验强平成交强度因子对后续收益、波动或流动性状态的解释能力。 |
| 91 | 微观结构与量价研究指标（KeyPeriod_amount_low50pct） | 通用 / 跨资产 | `A_t = a_t\mathbf{1}(a_t\le q_{0.50}(a))` | 重点时段成交金额处于日内后50%分位的成交金额因子。 |
| 92 | 微观结构与量价研究指标（KeyPeriod_amount_top30pct） | 通用 / 跨资产 | `A_t = a_t\mathbf{1}(a_t\ge q_{0.70}(a))` | 重点时段成交金额处于日内前30%分位的成交金额因子。 |
| 93 | 微观结构与量价研究指标（KeyPeriod_price_high5pct） | 通用 / 跨资产 | `P_t = p_t\mathbf{1}(p_t\ge q_{0.95}(p))` | 重点时段价格位于当日最高5%分位的价格因子。 |
| 94 | 微观结构与量价研究指标（KeyPeriod_price_low5pct） | 通用 / 跨资产 | `P_t = p_t\mathbf{1}(p_t\le q_{0.05}(p))` | 重点时段价格位于当日最低5%分位的价格因子。 |
| 95 | 微观结构与量价研究指标（KeyPeriod_ret_high5pct） | 通用 / 跨资产 | `R_t = r_t\mathbf{1}(r_t\ge q_{0.95})` | 重点时段处于日内收益最高5%分位的收益因子。 |
| 96 | 微观结构与量价研究指标（KeyPeriod_ret_low5pct） | 通用 / 跨资产 | `R_t = r_t\mathbf{1}(r_t\le q_{0.05})` | 重点时段处于日内收益最低5%分位的收益因子。 |
| 97 | 微观结构与量价研究指标（KeyPeriod_ret_zero） | 通用 / 跨资产 | `R_t = \mathbf{1}(r_t = 0)` | 重点时段收益为零的横盘状态指标，统计逐笔数据聚合到重点分钟后的零收益占比。 |
| 98 | 微观结构与量价研究指标（KeyPeriod_sync_low50pct） | 通用 / 跨资产 | `S_t = s_t\mathbf{1}(s_t\le q_{0.50}(s))` | 重点时段量价协同得分处于低分位的背离因子。 |
| 99 | 成交后短期标记收益因子 | A股 / 股票 / 商品期货 / CTA | `L^{markout}_t=E[r_{t\to t+H}\mid fill_t]` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验成交后短期标记收益因子对后续收益、波动或流动性状态的解释能力。 |
| 100 | 成交量不平衡率因子 | A股 / 股票 / 商品期货 / CTA | `\mathrm{VIR}_t=\frac{V^{buy}_t-V^{sell}_t}{V^{buy}_t+V^{sell}_t}` | Volume imbalance rate predicts future returns from active buy/sell volume. |
| 101 | 成交量共性预测因子 | A股 / 股票 / 商品期货 / CTA | `V_{i,t+h}=\alpha_i+\beta_iV_{M,t+h}+\gamma^\top u_{i,t}+\varepsilon_{i,t+h}` | Cross-sectional commonality is used to forecast stock volume. |
| 102 | 成交量分析 | 商品期货 / CTA / 债券 / 利率 | `\text{成交量分析} = \begin{cases} \text{活跃}, & \text{短期平均成交量} > \text{长期平均成交量} \\ \text{平稳}, & \text{短期平均成交量} \leq ` | 成交量分析因子捕捉市场交易活跃程度的变化，当短期成交量高于长期成交量时，预期标的在日度周期呈正向收益特征。 |
| 103 | 成交量推进强度因子（Volume Propulsion） | A股 / 股票 | `\text{Signed candle thrust} = \frac{C_t - O_t}{H_t - L_t} \quad \text{where} \quad H_t - L_t \neq 0 \text{Rela` | 当资产的成交量相对于基准变动时，预期标的在日度周期呈正向收益特征。 |
| 104 | 技术形态健康得分 | A股 / 股票 | `得分 = \frac{MACD_{柱状图} + DIF_{线} + RSI}{3}` | 当技术形态健康得分越过恢复线时，表明市场健康状况良好，短期与中期趋势转多。 |
| 105 | 技术规则累计收益因子 | 通用 / 跨资产 | `\prod_{t=1}^{T}(1+r_t s_t)-1_{49}` | 技术规则累计收益因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 106 | 技术规则胜率因子 | 通用 / 跨资产 | `\frac{1}{T}\sum_{t=1}^{T}\mathbf{1}(r_ts_t>0)_{50}` | 技术规则胜率因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 107 | 投机波动因子 | 通用 / 跨资产 | `SpecVol_t = \sqrt{\frac{1}{n-1}\sum_{i=1}^{n}(r_i-\bar r)^2}` | 用分钟收益标准差度量短期投机热度和不稳定性。 |
| 108 | 投资者类型分层端到端因子 | 通用 / 跨资产 | `\text{C}_{tb}(p) = \text{BuyTurn}_{tb} \cdot \text{D}_{tb}(p) + \text{SellTurn}_{tb} \cdot \text{C}_{tb}(p) - ` | 不同投资者类型的持仓成本和交易行为差异导致市场参与者在不同成本区间上的存量持仓结构存在异质性，通过端到端建模可以捕捉这些差异带来的非线性Alpha信息。 |
| 109 | 操纵状态切换因子 | 通用 / 跨资产 | `\frac{Pr(M_t=1)}{Pr(M_t=0)+1}_{60}` | 操纵状态切换因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 110 | 收益创新波动率因子 | A股 / 股票 / 商品期货 / CTA | `\omega_r=\sqrt{\operatorname{Var}(\varepsilon^r_t)}` | Return innovation volatility is reported as a structural SVAR parameter. |
| 111 | 新流入筹码盈利比例 | A股 / 股票 | `\text{inflow\_profit\_ratio} = \frac{\sum_{i} \mathbb{I}(\text{cost}_i \leq \text{close})}{\sum_{i} \text{volu` | 新流入筹码盈利比例因子捕捉了投资者在不同成本区间上的持仓结构差异，反映了近期交易资金的盈亏状态和交易摩擦。 |
| 112 | 日内周期成交量占比因子 | A股 / 股票 / 商品期货 / CTA | `s_{t,j}=\frac{V_{t,j}}{\sum_{k=1}^{J}V_{t,k}}` | CMEM periodic component captures the intraday U/J-shaped profile. |
| 113 | 日内换手率因子 | A股 / 股票 | `P_i = \sum_{j=1}^{20} \text{日内收益}_j \cdot \mathbb{I}(\text{日内换手率}_j \in \text{第}i\text{组})` | 高换手率下的日内收益反转信号更强，高换手率端的日内收益反转效应更显著。 |
| 114 | 日内波动率共性因子 | A股 / 股票 / 商品期货 / CTA | `\mathrm{RV}_{i,t}^{(h)}=\alpha_i+\beta_i\mathrm{RV}_{M,t}^{(h)}+u_{i,t}` | Commonality is estimated by regressing stock RV on market RV. |
| 115 | 日内相关性变化因子 | A股 / 股票 / 商品期货 / CTA | `\Delta\rho_{i,t}=\rho_{i,t}^{close}-\rho_{i,t}^{open}` | Differences in intraday correlation changes drive beta variation across stocks. |
| 116 | 时序动量 | A股 / 股票 / 商品期货 / CTA | `\frac{1}{h} \sum_{s=1}^{h} \delta_{t-s}` | 时序动量因子捕捉长期趋势中的惯性，当市场处于趋势状态且趋势信噪比较高时，该因子能够有效识别趋势信号。 |
| 117 | 最佳报价订单流不平衡因子 | A股 / 股票 / 商品期货 / CTA | `f_t=\sum_{e\in t}\left( e^{bid}_e-e^{ask}_e\right)` | OFI is constructed from one-second BBO data. |
| 118 | 最佳档订单流不平衡因子 | A股 / 股票 / 商品期货 / CTA | `OFI_t^{best}=\Delta V^{bid}_{t,1}-\Delta V^{ask}_{t,1}` | Best-level order-flow imbalance is an additional intraday volume predictor. |
| 119 | 期权成交量突增因子 | 股指期货 / 期权 | `\frac{V_t-\bar V_{30,t}}{\bar V_{30,t}}_{58}` | 期权成交量突增因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 120 | 期权逐分钟价格速度因子 | 股指期货 / 期权 | `\frac{P_t-P_{t-1}}{\Delta t}_{57}` | 期权逐分钟价格速度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 121 | 期货价差 | 商品期货 / CTA | `期货价差 = 期货价格 - 现货价格` | 期货价差因子捕捉了市场参与者对未来价格预期的分歧，当期货价格高于现货价格时，预期标的在日度周期呈正向收益特征。 |
| 122 | 期货升贴水数据 | 商品期货 / CTA | `升贴水 = 现货价格 - 期货价格` | 期货升贴水数据反映了期货品种相对于现货市场的价格偏离程度，当现货价格高于期货价格时，期货价格存在被低估的可能，反之则存在被高估的可能。 |
| 123 | 期货基差 | A股 / 股票 / 商品期货 / CTA | `F_t = F_{\text{期货合约价格},t} - F_{\text{现货价格},t}` | 期货基差的变化反映了市场对未来风险的定价，当期货价格相对于现货价格出现较大偏离时，往往预示着市场风险偏好的变化。 |
| 124 | 期货流动性恢复速度因子 | 商品期货 / CTA | `\frac{\tau_{20,t}^{-1}}{1+\Delta s_{20,t}/(s_{20,t}+\epsilon_{20})}` | 期货流动性恢复速度因子能够将来源文档中的恢复时长、价差变化、基准价差、平滑项信息转化为可回测信号。 |
| 125 | 机构散户筹码成本差 | A股 / 股票 | `\text{机构筹码成本} - \text{散户筹码成本}` | 当机构持有筹码的平均成本高于散户时，说明机构相较散户在更高价格区间完成建仓，表明机构投资者可能在市场调整后重新配置，预示着未来股价可能上涨。 |
| 126 | 极端价格加速因子 | 通用 / 跨资产 | `Accel_t = r_t-r_{t-1}` | 相邻分钟收益差刻画股价极端加速现象。 |
| 127 | 标准化展期收益因子 | 商品期货 / CTA | `z_{carry,t} = \tanh \left( \text{clip} \left( \text{EMA}_{5}(RY_t) \right) \right) \\ z_{trend,t} = \tanh \lef` | 标准化展期收益因子通过标准化和多层过滤处理，提高展期收益因子的稳健性，捕捉商品期货中的展期收益信号。 |
| 128 | 正向大跳跃方差因子（RLJVP） | A股 / 股票 / 商品期货 / CTA | `J^{RLJVP}_{i,t}=\sum_{k=1}^{n_t}(\Delta p^{jump}_{i,t,k})^2\mathbf{1}_{\Delta p>q_{0.95}}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验正向大跳跃方差因子（RLJVP）对后续收益、波动或流动性状态的解释能力。 |
| 129 | 正向跳跃累计收益因子（JPR） | A股 / 股票 / 商品期货 / CTA | `J^{JPR}_{i,t}=\sum_{k=1}^{n_t}\max(\Delta p^{jump}_{i,t,k},0)` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验正向跳跃累计收益因子（JPR）对后续收益、波动或流动性状态的解释能力。 |
| 130 | 正收益贡献头部占比 | A股 / 股票 | `\sum_{k \in Top} c^+_{k,t} / \sum_k c^+_{k,t}` | 当市场上涨依赖于极少数行业时，正收益贡献头部占比将较高，表明市场难以通过截面因子获得超额收益。 |
| 131 | 残差成交量波动率因子 | A股 / 股票 | `\text{残差成交量波动率} = \frac{\sum_{i=1}^{20} \left\| \text{收益率}_i \right\| / \text{成交额}_i}{20}` | 高频交易中的成交量波动率能够捕捉到市场中的流动性变化和交易行为特征，进而预测未来收益。 |
| 132 | 残差振幅波动率因子 | A股 / 股票 | `\text{残差振幅波动率} = \frac{\sum_{i=1}^{20} \|R_i\|}{\sum_{i=1}^{20} V_i} \quad \text{其中} \quad R_i \text{为第} i \te` | 高频交易中的价格振幅波动与未来收益存在显著相关性。 |
| 133 | 每日下午3点到收盘的收益率 | A股 / 股票 / 海外股票 / 期货 | `LH_{i,t} = (P_{i,t}^{16:00} - P_{i,t}^{15:00}) / P_{i,t}^{15:00} \quad \text{where} \quad P_{i,t}^{15:00} \tex` | 每日从下午3点到收盘的收益率捕捉到了市场在特定时间段内的反转效应。该效应在2016年至2019年期间显著，但自2020年起反转效应减弱。 |
| 134 | 永续合约标记价基差偏离因子 | A股 / 股票 / 商品期货 / CTA | `P^{mark}_t=\frac{P^{mark}_t-P^{index}_t}{P^{index}_t+\epsilon}` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验永续合约标记价基差偏离因子对后续收益、波动或流动性状态的解释能力。 |
| 135 | 波动状态切换因子 | 商品期货 / CTA | `\text{状态权重} = \frac{\text{短期波动率}}{\text{中期波动率}} \quad \text{短期波动偏低时侧重展期收益分支，波动抬升时则逐步切换至波动调整20日动量} \times \text` | 在不同波动状态下，期限结构与动量信号的适用性存在差异：行情相对平稳时，近远月展期收益通常表现较稳健；而当波动率显著放大时，顺应价格趋势并结合同合约持仓变化往往更具参考意义。 |
| 136 | 流动性压力因子 | A股 / 股票 / ETF / 基金 | `\frac{\sum_{f} w_{i,f,t} * Flow_{f,t}}{MA20(Amount_{i,t})}` | ETF资金流入对不同流动性水平的股票产生不同的冲击程度，流动性压力大的个股未来收益率较低。 |
| 137 | 滞后订单流分量因子 | 通用 / 跨资产 | `OI_t^{lag}=\sum_{k=1}^{12}\phi_kOI_{t-k}` | 滞后订单流分量因子通过公式刻画The Quarter-Hour Effect: Periodic Algorithmic Trading and Return Predictab… |
| 138 | 物理势阱振荡器因子（Oscillator Well） | A股 / 股票 | `At = \frac{d}{d t} \text{Cov}_N(r_i^{u-1}) \quad \text{and} \quad \Delta A_t = A_t - A_{t-q} \quad \text{and} ` | 该因子捕捉市场中的加速、相对反弹、临界减缓、共识和成交量推动现象，通过波动率比值和趋势方向性定义交易信号。 |
| 139 | 皮尔逊相关系数 | 商品期货 / CTA | `\text{相关系数} = \frac{\sum_{i=1}^{n} (x_i - \bar{x})(y_i - \bar{y})}{\sqrt{\sum_{i=1}^{n} (x_i - \bar{x})^2} \cd` | 当席位净持仓与品种价格之间存在显著的正相关性时，预期标的在日度周期内呈正向收益特征。 |
| 140 | 相对波动率因子 | A股 / 股票 / 商品期货 / CTA | `\mathrm{RVratio}_{i,t}=\frac{\sqrt{\mathrm{RV}_{i,t}}}{\sqrt{\mathrm{RV}_{m,t}}}` | Relative volatility is used to explain beta dynamics. |
| 141 | 瞬时价格冲击因子 | A股 / 股票 / 商品期货 / CTA | `I_{rf}(0)=\mathrm{IRF}_{rf}(0)` | Instantaneous impact is defined by the impulse response at zero horizon. |
| 142 | 短端DAR（Short DAR） | A股 / 股票 | `\text{DAR}_t^{short} = \frac{\text{AR}_t^{short} - \text{AR}_t^{base}}{\sigma_t}` | 当吸收率的短期状态高于其历史基准状态时，说明行业间风险共振增强，系统性风险集中度上升；反之，当吸收率的短期状态低于其历史基准状态时，说明行业间风险共振减弱，系统性风险集中度下降。 |
| 143 | 突破动量因子 | A股 / 股票 | `\text{突破动量} = \frac{\text{收盘价} - \text{三角形突破日的开盘价}}{\text{三角形突破日的开盘价}}` | 突破动量因子捕捉市场在三角突破日释放的信号，通过计算个股的突破动量来预测未来一段时间内的投资收益。 |
| 144 | 简单移动平均线（SMA） | 债券 / 利率 | `\sum_{i=1}^{n} P_i / n` | 当市场趋势稳定时，简单移动平均线（SMA）预期在每日价格中呈正收益特征。 |
| 145 | 累计收益上界距离因子 | 通用 / 跨资产 | `\frac{R_{max}-R_T}{R_{max}}_{51}` | 累计收益上界距离因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 146 | 网络信息传递速度因子 | 通用 / 跨资产 | `\frac{d_{ij,t}}{\Delta t}_{44}` | 网络信息传递速度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 147 | 聚集区间均值偏离因子 | A股 / 股票 / 商品期货 / CTA | `J^{dev}_{i,t}=\bar j_{cluster,t}-\bar j_{day,t}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验聚集区间均值偏离因子对后续收益、波动或流动性状态的解释能力。 |
| 148 | 聪明交易成交额权重因子 | 通用 / 跨资产 | `\sum_{j=1}^{n_2} w_{2,j,t}\frac{a_{2,j,t}}{A_{2,t}}` | 聪明交易成交额权重因子能够将来源文档中的样本权重、成交额、总成交额信息转化为可回测信号。 |
| 149 | 聪明价格冲击因子 | A股 / 股票 | `Q = \frac{R_t^+ - R_t^-}{V_t^+ + V_t^-}` | 聪明价格冲击因子捕捉信息驱动型价格变化，高聪明度时刻前后收益差较大的时刻表明信息优势方的主动介入。 |
| 150 | 聪明分钟因子 | 通用 / 跨资产 | `F = \frac{\|P_t - P_{t-1}\|}{\sqrt{V_t}}` | 成交量特别大的分钟内价格变化可能包含更强的短期价格冲击，对之后的反转可能会更加明显。 |
| 151 | 聪明度指标S | A股 / 股票 | `\|𝑅𝑡\|/(𝑉𝑡^0.25)` | 聪明钱交易往往呈现单笔订单数量更大、订单报价更为激进的基本特征，通过构造聪明度指标S，可以识别出具有信息优势的交易行为。 |
| 152 | 聪明钱成交量衰减因子 | 通用 / 跨资产 | `Q = \begin{cases} 1 & \text{如果在高} S_t \text{样本中，后成交量相对前序显著萎缩} \\ 0 & \text{否则} \end{cases}` | 聪明钱成交量衰减因子捕捉高聪明度时刻后成交量显著萎缩的时刻，识别信息优势方的定向交易行为。 |
| 153 | 自适应粒度门控因子 | A股 / 股票 / 商品期货 / CTA | `g_t=\sigma(W_g[\sigma_t,\lambda_t]^\top+b_g)` | Gating fuses multi-resolution representations using local market conditions. |
| 154 | 行业主买资金占比因子 | 通用 / 跨资产 | `\frac{B_{9,t}^{industry}}{B_{9,t}^{industry}+S_{9,t}^{industry}+\epsilon_{9}}` | 行业主买资金占比因子能够将来源文档中的行业主买额、行业主卖额、平滑项信息转化为可回测信号。 |
| 155 | 行业情绪波动因子 | A股 / 股票 | `\Delta E_t=E_t-E_{t-1}` | 行业情绪波动因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 156 | 行业成交额集中度 | A股 / 股票 | `\text{HHIt} = \left( \sum_{k} s_{k,t}^2 - \frac{1}{K_t} \right) / \left( 1 - \frac{1}{K_t} \right)` | 行业成交额集中度高的市场状态通常意味着资金集中在少数行业或主题上，导致因子的有效性降低。当市场资金集中在少数行业时，因子从广泛截面差异中获取信息的空间被压缩，导致因子的有效性下降。 |
| 157 | 行业波动率相对差因子 | A股 / 股票 | `\sigma^{\mathrm{up}}_t-\sigma^{\mathrm{down}}_t` | 行业波动率相对差因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 158 | 行业相对交易换手率 | A股 / 股票 | `\text{RT} = \frac{\text{Turnover}_i - \text{median(Turnover)}}{\text{median(Turnover)}} \quad \text{for each s` | 行业相对交易换手率（IRT）在高交易集中度的行业中表现出显著的负相关性，当行业相对换手率位于历史高位时，往往意味着多空分歧达到顶峰，筹码加速在不同投资者之间进行交换，上涨动力趋于… |
| 159 | 行业相对交易集中度 | A股 / 股票 | `\frac{\sum_{i \in I} RTV_i(t)}{\sum_{i \in M} RTV_i(t)}` | 行业相对交易集中度（RITC）较高的行业面临较大的调整风险，而较低的行业配置性价比较高。 |
| 160 | 行业相对扩散指数 | A股 / 股票 | `\text{行业相对扩散指数} = \sum_{i \in I} \text{sgn}(\text{CER}_{i,t}) \times \text{Total Value}_{i,t} \times \text{Wei` | 行业相对扩散指数能够捕捉行业交易情绪的真实边际变化，通过统计行业内阶段性战胜市场平均水平的股票总市值占比来反映行业交易情绪的边际变化。 |
| 161 | 行业资金流五分钟加速度因子 | 通用 / 跨资产 | `\left(F_{10,t}^{5m}-F_{10,t-1}^{5m}\right)-\left(F_{10,t-1}^{5m}-F_{10,t-2}^{5m}\right)` | 行业资金流五分钟加速度因子能够将来源文档中的当前流量、上一流量、前二流量信息转化为可回测信号。 |
| 162 | 行业资金流横截面分位因子 | 通用 / 跨资产 | `\frac{\operatorname{rank}_{11}(F_{11,t})-1}{N_{11,t}-1}` | 行业资金流横截面分位因子能够将来源文档中的行业排名、行业数、行业流量信息转化为可回测信号。 |
| 163 | 订单不平衡因子 | 通用 / 跨资产 | `OI_t=OF_t/\sum_{k\in t}V_k\in[-1,1]` | 订单不平衡因子通过公式刻画The Quarter-Hour Effect: Periodic Algorithmic Trading and Return Predictabil… |
| 164 | 订单价格距离不平衡因子 | A股 / 股票 / 商品期货 / CTA | `\mathrm{OID}_t=\frac{\sum_{l=1}^{L}(d^{ask}_{t,l}-d^{bid}_{t,l})}{\sum_{l=1}^{L}(d^{ask}_{t,l}+d^{bid}_{t,l})}` | Multi-level order price distance imbalance predicts future returns. |
| 165 | 订单平均数量不平衡因子 | A股 / 股票 / 商品期货 / CTA | `\mathrm{OIQ}_t=\frac{\sum_{l=1}^{L}(q^{bid}_{t,l}-q^{ask}_{t,l})}{\sum_{l=1}^{L}(q^{bid}_{t,l}+q^{ask}_{t,l})}` | Order-average quantity imbalance summarizes book shape. |
| 166 | 订单流创新波动率因子 | A股 / 股票 / 商品期货 / CTA | `\omega_f=\sqrt{\operatorname{Var}(\varepsilon^f_t)}` | Flow innovation volatility is reported for order-flow shocks. |
| 167 | 象限相关性因子 | A股 / 股票 / 商品期货 / CTA | `\hat\rho_Q=\frac{1}{n}\sum_{j=1}^{n}\operatorname{sign}((x_j-\tilde x)(y_j-\tilde y))` | Quadrant estimator uses sign concordance and is robust to volatility dynamics. |
| 168 | 负向跳跃方差因子（RJVN） | A股 / 股票 / 商品期货 / CTA | `J^{RJVN}_{i,t}=\sum_{k=1}^{n_t}(\min(\Delta p^{jump}_{i,t,k},0))^2` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验负向跳跃方差因子（RJVN）对后续收益、波动或流动性状态的解释能力。 |
| 169 | 负向跳跃累计收益因子（JNR） | A股 / 股票 / 商品期货 / CTA | `J^{JNR}_{i,t}=\sum_{k=1}^{n_t}\min(\Delta p^{jump}_{i,t,k},0)` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验负向跳跃累计收益因子（JNR）对后续收益、波动或流动性状态的解释能力。 |
| 170 | 趋势信噪比(TSI)量化趋势的可交易性 | A股 / 股票 / 商品期货 / CTA | `\text{TSI} = \frac{\text{长期趋势强度}}{\text{背景噪声水平}}` | 当长期趋势强度显著大于背景噪声时，趋势信号处于可探测区间，适合执行趋势策略。 |
| 171 | 跨资产共同冲击残差因子 | A股 / 股票 / 商品期货 / CTA | `L^{shock}_t=\widehat{Cov}^{realized}_t-\widehat{Cov}^{Hawkes,idio}_t` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验跨资产共同冲击残差因子对后续收益、波动或流动性状态的解释能力。 |
| 172 | 跳空动量因子 | A股 / 股票 | `\text{跳空动量} = \frac{\text{高开跳空日收盘价} - \text{前一日收盘价}}{\text{前一日收盘价}}` | 高开跳空日的市场信号能够有效预测个股未来一段时间内的投资收益。 |
| 173 | 跳跃偏度因子（Jump Skew） | A股 / 股票 / 商品期货 / CTA | `J^{skew}_{i,t}=\frac{n_t^{-1}\sum_k(\Delta p^{jump}_{k}-\bar j_t)^3}{(n_t^{-1}\sum_k(\Delta p^{jump}_{k}-\bar ` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验跳跃偏度因子（Jump Skew）对后续收益、波动或流动性状态的解释能力。 |
| 174 | 跳跃峰度因子（Jump Kurtosis） | A股 / 股票 / 商品期货 / CTA | `J^{kurt}_{i,t}=\frac{n_t^{-1}\sum_k(\Delta p^{jump}_{k}-\bar j_t)^4}{(n_t^{-1}\sum_k(\Delta p^{jump}_{k}-\bar ` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验跳跃峰度因子（Jump Kurtosis）对后续收益、波动或流动性状态的解释能… |
| 175 | 跳跃总方差因子（RJV） | A股 / 股票 / 商品期货 / CTA | `J^{RJV}_{i,t}=\sum_{k=1}^{n_t}(\Delta p^{jump}_{i,t,k})^2` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验跳跃总方差因子（RJV）对后续收益、波动或流动性状态的解释能力。 |
| 176 | 跳跃方差偏向因子（SJ） | A股 / 股票 / 商品期货 / CTA | `J^{SJ}_{i,t}=\frac{J^{pos}_{i,t}-J^{neg}_{i,t}}{J^{abs}_{i,t}+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验跳跃方差偏向因子（SJ）对后续收益、波动或流动性状态的解释能力。 |
| 177 | 跳跃波动率相对值因子（SRJV） | A股 / 股票 / 商品期货 / CTA | `J^{SRJV}_{i,t}=\frac{\sqrt{J^{pos}_{i,t}}-\sqrt{J^{neg}_{i,t}}}{\sqrt{J^{pos}_{i,t}}+\sqrt{J^{neg}_{i,t}}+\eps` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验跳跃波动率相对值因子（SRJV）对后续收益、波动或流动性状态的解释能力。 |
| 178 | 跳跃累计净值因子（JR） | A股 / 股票 / 商品期货 / CTA | `J^{JR}_{i,t}=\sum_{k=1}^{n_t}\Delta p^{jump}_{i,t,k}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验跳跃累计净值因子（JR）对后续收益、波动或流动性状态的解释能力。 |
| 179 | 量价空间欧氏距离因子 | A股 / 股票 | `\text{Euc\_Dist} = \sqrt{(num_trades - \text{mean}(num_trades))^2 + (amount - \text{mean}(amount))^2}` | 当成交笔数与成交金额/成交总量之间产生巨大的欧氏距离时，意味着流动性结构出现极端背离，因子能够敏锐捕捉这种流动性结构断裂的信息。 |
| 180 | 量价资金共振因子 | A股 / 股票 | `\operatorname{sign}(r_t)\operatorname{sign}(\Delta\ln V_t)` | 量价资金共振因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 181 | 量价预测残差因子 | A股 / 股票 | `R_t-\hat\beta_t R^{\mathrm{mkt}}_t` | 量价预测残差因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 182 | 长期价格冲击因子 | A股 / 股票 / 商品期货 / CTA | `I_{rf}(\infty)=\sum_{h=0}^{\infty}\mathrm{IRF}_{rf}(h)` | Long-run impact aggregates impulse responses. |
| 183 | 长端DAR（Long DAR） | A股 / 股票 | `\text{Long DAR} = \frac{\text{AR}_t^{\text{short}} - \text{AR}_t^{\text{base}}}{\sigma_t}` | 当吸收率高于中长期风险中枢时，说明行业收益率的波动越来越多地由少数共同因子解释，市场从“分化交易”转向“共振交易”，系统性风险集中度上升；反之，当吸收率低于中长期风险中枢时，说明… |
| 184 | 隔夜换手率因子 | A股 / 股票 | `NEW_Overnight = \frac{Overnight_part1 - \text{mean}(Overnight_part1)}{\text{std}(Overnight_part1)} + \frac{Ove` | 隔夜换手率较高的股票隔夜收益表现为动量，而隔夜换手率较低的股票隔夜收益表现为反转。 |
| 185 | 隔夜日间相关性前50与后50相减因子 | A股 / 股票 | `\text{corr}_{\text{top50}} - \text{corr}_{\text{bottom50}} = \frac{1}{50} \sum_{i=1}^{50} \text{Corr}(r_{i,t-1` | 隔夜收益和日间收益的相关性较高的股票可能在隔夜信息效应中表现更优，而相关性较低的股票可能在隔夜信息效应中表现较差 |
| 186 | 隔夜日间相关性前50只股票因子 | A股 / 股票 | `\text{corr}_{i,t} = \frac{\sum_{t=1}^{T} (r_{i,t} - \bar{r}_{i}) (r_{i,t+1} - \bar{r}_{i+1})}{\sqrt{\sum_{t=1}` | 隔夜收益和日间收益的相关性较高的股票，其隔夜信息对日间交易的影响较大。 |
| 187 | 隔夜日间相关性后50只股票因子 | A股 / 股票 | `\text{相关性均值} = \frac{1}{N} \sum_{i=1}^{N} \text{隔夜收益}_i \cdot \text{日间收益}_i` | 隔夜收益和日间收益的相关性较低的股票，其隔夜收益和日间收益之间存在反转效应，即隔夜收益较低的股票在日间收益中表现较好。 |
| 188 | 隔夜日间相关性绝对值因子 | A股 / 股票 | `\text{corr}_{ij} = \left\| \frac{\sum_{t=1}^{T} (r_{i,t} - \bar{r}_i)(r_{j,t+1} - \bar{r}_j)}{\sqrt{\sum_{t=1}` | 隔夜收益和日间收益的相关性可以捕捉股票间的关联特征，通过构建领先群组和滞后群组，可以识别隔夜信息效应。 |
| 189 | 隔夜跳空标准化因子 | 通用 / 跨资产 | `\frac{O_t-C_{prev}}{\sigma_{overnight}}_{34}` | 隔夜跳空标准化因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 190 | 顶部切换日的切换动量 | A股 / 股票 | `\text{切换动量} = \frac{\text{顶部切换日后的收益}}{\text{顶部切换日前的收益}}` | 顶部切换日的切换动量因子捕捉市场顶部切换日的信号，预期在顶部切换日之后，个股的切换动量将影响其未来一段时间内的收益表现。 |
| 191 | 首柱成交量基线偏离因子 | 通用 / 跨资产 | `\frac{V_{first,t}-\bar V_{first}}{\bar V_{first}}_{35}` | 首柱成交量基线偏离因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 192 | 高成交量节点 | 通用 / 跨资产 | `HVN = \begin{cases} \text{交易量最大的价格水平} & \text{交易量最大的价格水平} \\ \text{交易量较小的价格水平} & \text{交易量较小的价格水平} \end{cases}` | 高成交量节点（HVN）代表买卖双方认为的公平价值，未来可能成为支撑或阻力。 |
| 193 | 高波动区间 | A股 / 股票 | `高波动区间因子通过识别价格路径中的高波动区间来预测股票的未来收益。该因子通过识别特定的几何特征，如孤立上升脉冲、持续上升趋势、晚期突破和高波动区间，来捕捉股票的未来收益特征。这些几何特征反映了市场的波动性和趋势性，从而影` | 高波动区间因子通过识别价格路径中的高波动区间来预测股票的未来收益。该因子通过识别特定的几何特征，如孤立上升脉冲、持续上升趋势、晚期突破和高波动区间，来捕捉股票的未来收益特征。 |
| 194 | 高频动量反转差 | 通用 / 跨资产 | `MR_t = Mom_{short,t}-Mom_{long,t}` | 短期与长期分钟动量差，用于识别动量反转。 |
| 195 | 高频成交密度因子 | A股 / 股票 | `\frac{N_t}{\Delta t}` | 高频成交密度因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 196 | 高频波动率结构因子 | 通用 / 跨资产 | `VR_t = \sigma_{short,t}/\sigma_{long,t}` | 短长窗口高频波动率之比，刻画波动率结构变化。 |
| 197 | 高频赫斯特持续性因子 | 通用 / 跨资产 | `H_t-0.5_{45}` | 高频赫斯特持续性因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 198 | 高频量价协同 | 通用 / 跨资产 | `PV_t = Corr(r_{1:n},\Delta v_{1:n})` | 窗口内分钟收益与成交量变化的相关系数。 |

## 小时频 (1h~4h)（87 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 151策略：BTC技术概率方向因子 | 通用 / 跨资产 | `B^{82}_t=\sigma\!\left(\sum_{j=1}^{p}w_jx_{j,t}+b\right)` | 用技术指标输入神经网络并经过Sigmoid输出BTC短期上涨概率，形成高频方向因子。 |
| 2 | 151策略：BTC推文情绪概率因子 | 通用 / 跨资产 | `B^{84}_t=\Pr(Y_{t+1}=1\mid X_t)=\prod_{j=1}^{V}p_j^{x_j}(1-p_j)^{1-x_j}` | 用Bernoulli朴素贝叶斯将推文词袋映射为BTC上涨概率，捕捉社交媒体情绪对下一期方向的预测。 |
| 3 | 151策略：BTC预测置信度因子 | 通用 / 跨资产 | `B^{83}_t=\|2\hat p_t-1\|` | 将ANN预测概率转换为距中性的置信度，只有高置信度时才放大BTC交易方向。 |
| 4 | 22日波动率缩放价格变动 | 商品期货 / CTA | `Δ̃_{t,m}=Δ_{t,m}/σ_{22,t,m}` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 5 | ETF网格成交密度因子 | ETF / 基金 | `\frac{N_{95,t}^{fills}}{\Delta t_{95}(P_{95,t}^{high}-P_{95,t}^{low}+\epsilon_{95})}` | ETF网格成交密度因子能够将来源文档中的成交笔数、观察时长、区间高价信息转化为可回测信号。 |
| 6 | K线实体波动比因子 | 通用 / 跨资产 | `\frac{\|C_{34,t}-O_{34,t}\|}{H_{34,t}-L_{34,t}+\epsilon_{34}}` | K线实体波动比因子能够将来源文档中的收盘价、开盘价、最高价、最低价信息转化为可回测信号。 |
| 7 | K线收盘位置因子 | 通用 / 跨资产 | `\frac{C_{33,t}-L_{33,t}}{H_{33,t}-L_{33,t}+\epsilon_{33}}` | K线收盘位置因子能够将来源文档中的收盘价、最低价、最高价信息转化为可回测信号。 |
| 8 | K线缺口延续因子 | 通用 / 跨资产 | `\frac{O_{35,t}-C_{35,t-1}}{C_{35,t-1}}\operatorname{sign}(C_{35,t}-O_{35,t})` | K线缺口延续因子能够将来源文档中的开盘价、前收盘、当前收盘信息转化为可回测信号。 |
| 9 | K线趋势斜率因子 | 通用 / 跨资产 | `\frac{\sum_{j=0}^{9}(j-4.5)C_{36,t-j}}{\sum_{j=0}^{9}(j-4.5)^2+\epsilon_{36}}` | K线趋势斜率因子能够将来源文档中的历史收盘、序号、平滑项信息转化为可回测信号。 |
| 10 | Lookback-straddle趋势分数 | 商品期货 / CTA | `T_{t,n}=Φ(ln(S_t/m_{t,n})/(σ_n√n))−Φ(ln(M_{t,n}/S_t)/(σ_n√n))` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 11 | 不平衡约束 | 商品期货 / CTA | `v_t-S_t^{\top}b_t=0` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 12 | 买卖价差状态 | 商品期货 / CTA | `Spread_t=Ask_t−Bid_t` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 13 | 交易成本项 | 商品期货 / CTA | `C_tc=Σ_{i,j} τ_i\|b_i\|+s_{i,j}b_i` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 14 | 价格未平仓量背离因子 | A股 / 股票 / 商品期货 / CTA | `P^{divOI}_t=\operatorname{sgn}(r_t)\operatorname{sgn}(\Delta OI_t)` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验价格未平仓量背离因子对后续收益、波动或流动性状态的解释能力。 |
| 15 | 做市库存状态 | 商品期货 / CTA | `Inv_t=Inv_{t-1}+q_t^{buy}-q_t^{sell}` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 16 | 储能状态约束利用率因子 | 通用 / 跨资产 | `\frac{E_t-E_{min}}{E_{max}-E_{min}}_{7}` | 储能状态约束利用率因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 17 | 再平衡前成交提前量因子 | 通用 / 跨资产 | `\frac{N_{pre}}{N_{all}}_{85}` | 再平衡前成交提前量因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 18 | 再平衡预期价格漂移因子 | 通用 / 跨资产 | `\frac{P_{event}-P_{open}}{P_{open}}_{86}` | 再平衡预期价格漂移因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 19 | 加密货币多尺度收益波动因子 | 通用 / 跨资产 | `\sqrt{\sum_{m\in\mathcal{M}}w_m r_{m,t}^2}_{93}` | 加密货币多尺度收益波动因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 20 | 加密货币技术指标集成因子 | 通用 / 跨资产 | `\frac{1}{J}\sum_{j=1}^{J}w_jz_{j,t}` | 加密货币技术指标集成因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 21 | 单位波动价格差 | 商品期货 / CTA | `Δ̃_{t,m}=Δ_{t,m}/σ_{22,t,m}` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 22 | 回看最低价 | 商品期货 / CTA | `m_{t,n}=min_{t−n+1≤j≤t}S_j` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 23 | 回看最高价 | 商品期货 / CTA | `M_{t,n}=max_{t−n+1≤j≤t}S_j` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 24 | 国债期货短周期动量因子 | 债券 / 利率 | `\frac{P_{25,t}-P_{25,t-3}}{P_{25,t-3}}\cdot\exp(-\sigma_{25,t}^{10m})` | 国债期货短周期动量因子能够将来源文档中的期债价格、三期前价格、短波动率信息转化为可回测信号。 |
| 25 | 多周期趋势复合 | 商品期货 / CTA | `F_Trend=(1/\|N\|)Σ_{n∈N}T_{t,n}` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 26 | 季节性期货收益信号 | 商品期货 / CTA | `SeasonalSignal_t=\hat{seasonal_component}(r_t)` | Estimate recurring seasonal components in commodity-futures returns using regression or s… |
| 27 | 小时BTC双指数移动均线 | 商品期货 / CTA | `DEMA_t=2EMA_t−EMA(EMA)_t` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 28 | 小时BTC指数移动均线 | 商品期货 / CTA | `EMA_t=αY_t+(1−α)EMA_{t−1}, α=2/(N+1)` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 29 | 小时BTC简单移动均线 | 商品期货 / CTA | `SMA_N(t)=(1/N)Σ_{k=0}^{N−1}Y_{t−k}` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 30 | 小时分类置信度因子 | 通用 / 跨资产 | `\max_k P(y_t=k\mid x_t)_{55}` | 小时分类置信度因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 31 | 小时成交量季节性因子 | A股 / 股票 / 商品期货 / CTA | `L^{hvol}_t=\frac{V_t}{\operatorname{mean}(V\mid hour(t))+epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小时成交量季节性因子对后续收益、波动或流动性状态的解释能力。 |
| 32 | 小时技术动量因子 | 通用 / 跨资产 | `\frac{C_t-C_{t-4}}{C_{t-4}}_{56}` | 小时技术动量因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 33 | 小时换手成本调整收益因子 | 通用 / 跨资产 | `\sum_{h=1}^{H}(e_hr_h-c\|e_h-e_{h-1}\|)_{4}` | 小时换手成本调整收益因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 34 | 小时波动聚集因子 | 通用 / 跨资产 | `\frac{\sigma_{t}}{\sigma_{t-1}+1}_{95}` | 小时波动聚集因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 35 | 小时稀疏敞口因子 | 通用 / 跨资产 | `\frac{1}{H}\sum_{h=1}^{H}\|e_h\|_{3}` | 小时稀疏敞口因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 36 | 小时预测成本阈值因子 | A股 / 股票 / 商品期货 / CTA | `L^{abstain}_t=\mathbf{1}\{\|\hat r_{t+1}\|>c_{fee}+c_{slip}\}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小时预测成本阈值因子对后续收益、波动或流动性状态的解释能力。 |
| 37 | 小时预测方向命中率因子 | 通用 / 跨资产 | `\frac{1}{H}\sum_{h=1}^{H}\mathbf{1}(r_h\hat r_h>0)_{2}` | 小时预测方向命中率因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 38 | 小时预测绝对误差因子 | 通用 / 跨资产 | `\frac{\sum_{h=1}^{H}\|r_h-\hat r_h\|}{H}_{1}` | 小时预测绝对误差因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 39 | 小时预测误差尾部偏差因子 | A股 / 股票 / 商品期货 / CTA | `L^{errtail}_t=E[e_t\mid \|e_t\|>q_{0.9}]` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小时预测误差尾部偏差因子对后续收益、波动或流动性状态的解释能力。 |
| 40 | 小波中尺度能量因子 | A股 / 股票 / 商品期货 / CTA | `W^{E2}_t=\sum_{k}\|D_{2,t,k}(r)\|^2` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小波中尺度能量因子对后续收益、波动或流动性状态的解释能力。 |
| 41 | 小波低频趋势近似因子 | A股 / 股票 / 商品期货 / CTA | `W^{A}_t=\frac{1}{n}\sum_{k}A_{J,t,k}(r)` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小波低频趋势近似因子对后续收益、波动或流动性状态的解释能力。 |
| 42 | 小波生成元重构误差因子 | A股 / 股票 / 商品期货 / CTA | `W^{err}_t=\\|r_t-\hat r^{generator}_t\\|_2` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小波生成元重构误差因子对后续收益、波动或流动性状态的解释能力。 |
| 43 | 小波短尺度能量因子 | A股 / 股票 / 商品期货 / CTA | `W^{E1}_t=\sum_{k}\|D_{1,t,k}(r)\|^2` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小波短尺度能量因子对后续收益、波动或流动性状态的解释能力。 |
| 44 | 小波谱熵因子 | A股 / 股票 / 商品期货 / CTA | `W^{ent}_t=-\sum_{j}p_{j,t}\log(p_{j,t}+\epsilon)` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小波谱熵因子对后续收益、波动或流动性状态的解释能力。 |
| 45 | 小波赫斯特尺度因子 | A股 / 股票 / 商品期货 / CTA | `H^{wave}_t=\frac{\log(R_{j,t}/S_{j,t})}{\log(2^j)}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小波赫斯特尺度因子对后续收益、波动或流动性状态的解释能力。 |
| 46 | 小波跨尺度能量集中度因子 | A股 / 股票 / 商品期货 / CTA | `W^{conc}_t=\frac{E_{2,t}}{E_{1,t}+E_{2,t}+E_{3,t}+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小波跨尺度能量集中度因子对后续收益、波动或流动性状态的解释能力。 |
| 47 | 库存暴露斜率因子 | 通用 / 跨资产 | `\frac{I_t-I_{t-1}}{\Delta t}_{87}` | 库存暴露斜率因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 48 | 强平方向不平衡因子 | A股 / 股票 / 商品期货 / CTA | `P^{liqimb}_t=\frac{L^{long}_t-L^{short}_t}{L^{long}_t+L^{short}_t+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验强平方向不平衡因子对后续收益、波动或流动性状态的解释能力。 |
| 49 | 快慢EWMA趋势信号 | 商品期货 / CTA | `s_raw(i,t;τ)=EWMA_τ[p_i(t−1)]−EWMA_{4τ}[p_i(t−1)]` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 50 | 提交概率跳变因子 | 通用 / 跨资产 | `\frac{Pr(A_t=1)-Pr(A_{t-1}=1)}{\Delta t}_{88}` | 提交概率跳变因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 51 | 日内价格路径偏斜因子 | 通用 / 跨资产 | `\frac{Q_{0.75,t}+Q_{0.25,t}-2Q_{0.5,t}}{Q_{0.75,t}-Q_{0.25,t}}_{8}` | 日内价格路径偏斜因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 52 | 日内分布预测分位距因子 | 通用 / 跨资产 | `\frac{Q_{0.9,t}-Q_{0.1,t}}{Q_{0.5,t}}_{6}` | 日内分布预测分位距因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 53 | 日内情绪资金流因子 | 商品期货 / CTA | `F_flow=f(sentiment flow, capital flow)` | Use the paper-described series and causal timing, compute the indicator, then test its fo… |
| 54 | 日内流动性因子 | 商品期货 / CTA | `F_liquidity=f(spread,depth,turnover)` | Use the paper-described series and causal timing, compute the indicator, then test its fo… |
| 55 | 日内电池价差收益因子 | 通用 / 跨资产 | `\frac{(P^s_t-P^b_t)q_t}{1}` | 日内电池价差收益因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 56 | 日内量价因子 | 商品期货 / CTA | `F_pricevol=f(price,volume,returns)` | Use the paper-described series and causal timing, compute the indicator, then test its fo… |
| 57 | 日历价差收益 | 商品期货 / CTA | `Y_t^{c,d}=P_t^c−P_t^d` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 58 | 期限结构多空价差 | 商品期货 / CTA | `Spread_t=F_{near,t}−F_{far,t}` | Use the paper-described series and causal timing, compute the indicator, then test its fo… |
| 59 | 期限结构展期收益 | 商品期货 / CTA | `Carry_t=F_{near,t}−F_{far,t}` | Use the paper-described series and causal timing, compute the indicator, then test its fo… |
| 60 | 期限结构收敛收益 | 商品期货 / CTA | `ConvergencePnL=Spread_entry−Spread_exit` | Use the paper-described series and causal timing, compute the indicator, then test its fo… |
| 61 | 未平仓量成交量调节比因子 | A股 / 股票 / 商品期货 / CTA | `P^{OIV}_t=\frac{OI_t}{DollarVolume_t+\epsilon}` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验未平仓量成交量调节比因子对后续收益、波动或流动性状态的解释能力。 |
| 62 | 未平仓量报告偏差因子 | A股 / 股票 / 商品期货 / CTA | `P^{OIerr}_t=\frac{\|OI_{venue,t}-\operatorname{median}(OI_t)\|}{\operatorname{median}(OI_t)+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验未平仓量报告偏差因子对后续收益、波动或流动性状态的解释能力。 |
| 63 | 永续合约基差速度因子 | A股 / 股票 / 商品期货 / CTA | `P^{basisv}_t=\left(\frac{P^{perp}_t}{P^{spot}_t}-1\right)-\left(\frac{P^{perp}_{t-1}}{P^{spot}_{t-1}}-1\right)` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验永续合约基差速度因子对后续收益、波动或流动性状态的解释能力。 |
| 64 | 永续合约未平仓量变化因子 | A股 / 股票 / 商品期货 / CTA | `P^{dOI}_t=OI_t-OI_{t-1}` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验永续合约未平仓量变化因子对后续收益、波动或流动性状态的解释能力。 |
| 65 | 永续合约现货相关性稳定因子 | A股 / 股票 / 商品期货 / CTA | `P^{corr}_t=\operatorname{Corr}_{30}(r^p_t+r^s_t)` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验永续合约现货相关性稳定因子对后续收益、波动或流动性状态的解释能力。 |
| 66 | 永续合约现货领先回归因子 | A股 / 股票 / 商品期货 / CTA | `P^{lead}_t=\hat\beta_t\,r^{spot}_{t-1}-r^{perp}_t` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验永续合约现货领先回归因子对后续收益、波动或流动性状态的解释能力。 |
| 67 | 永续合约资金费率水平因子 | A股 / 股票 / 商品期货 / CTA | `P^{FR}_t=FR_t+\epsilon` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验永续合约资金费率水平因子对后续收益、波动或流动性状态的解释能力。 |
| 68 | 永续资金费率冲击因子 | 通用 / 跨资产 | `\frac{F_t-F_{t-1}}{\sigma_F+1}_{71}` | 永续资金费率冲击因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 69 | 波动率归一化趋势信号 | 商品期货 / CTA | `s_{i,t}^{τ}=s_raw(i,t;τ)/σ_i(t)` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 70 | 波动率标准化跳动点 | 商品期货 / CTA | `TickRatio_{i,m}=Ψ_i/σ_i` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 71 | 短期趋势复合 | 商品期货 / CTA | `F_ST=(T_{10}+T_{20}+T_{40}+T_{60})/4` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 72 | 社媒情绪技术交互因子 | 通用 / 跨资产 | `\frac{z^T_t z^S_t}{1+\|z^S_t\|}` | 社媒情绪技术交互因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 73 | 等风险趋势仓位 | 商品期货 / CTA | `w_i(t)∝s_{i,t}^{τ}/σ_i(t)` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 74 | 统计套利执行偏差因子 | 通用 / 跨资产 | `\frac{\|P_t-P^*_{t}\|}{P^*_{t}}_{91}` | 统计套利执行偏差因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 75 | 行业资金流持续性因子 | 通用 / 跨资产 | `\frac{1}{6}\sum_{h=1}^{6}\mathbf{1}\{F_{12,t-h}>0\}` | 行业资金流持续性因子能够将来源文档中的滞后流量、时间窗索引、指示函数信息转化为可回测信号。 |
| 76 | 资金费率与基差套利因子 | A股 / 股票 / 商品期货 / CTA | `P^{carry}_t=FR_t-\operatorname{ann}\left(\frac{P^{perp}_t}{P^{spot}_t}-1\right)` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验资金费率与基差套利因子对后续收益、波动或流动性状态的解释能力。 |
| 77 | 资金费率标准化因子 | A股 / 股票 / 商品期货 / CTA | `P^{FRz}_t=\frac{FR_t-\mu_{FR,30}}{\sigma_{FR,30}+\epsilon}` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验资金费率标准化因子对后续收益、波动或流动性状态的解释能力。 |
| 78 | 资金费率滚动惊奇因子 | A股 / 股票 / 商品期货 / CTA | `P^{FRsur}_t=FR_t-\frac{1}{24}\sum_{k=1}^{24}FR_{t-k}` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验资金费率滚动惊奇因子对后续收益、波动或流动性状态的解释能力。 |
| 79 | 赫斯特波动长期记忆因子 | A股 / 股票 / 商品期货 / CTA | `H^{vol}_t=H(\log RV_{t-n+1:t})-0.5` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验赫斯特波动长期记忆因子对后续收益、波动或流动性状态的解释能力。 |
| 80 | 跨交易所资金费率离散因子 | A股 / 股票 / 商品期货 / CTA | `P^{FRdisp}_t=\sqrt{\frac{1}{M}\sum_{m=1}^{M}(FR_{m,t}-\bar{FR}_t)^2}` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验跨交易所资金费率离散因子对后续收益、波动或流动性状态的解释能力。 |
| 81 | 跨尺度动量一致性因子 | 通用 / 跨资产 | `\frac{1}{M}\sum_{m=1}^{M}\mathbf{1}(r_{m,t}>0)_{94}` | 跨尺度动量一致性因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 82 | 路径变差因子 | 通用 / 跨资产 | `\sum_{t=1}^{T}\|\Delta X_t\|_{92}` | 路径变差因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 83 | 路径签名一阶增量因子 | 通用 / 跨资产 | `\\frac{X_T-X_0}{T}_{89}` | 路径签名一阶增量因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 84 | 路径签名二阶交互因子 | 通用 / 跨资产 | `\frac{1}{T}\sum_{t=1}^{T}X_t^2` | 路径签名二阶交互因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |
| 85 | 链上净流入压力因子 | A股 / 股票 / 商品期货 / CTA | `L^{netflow}_t=\frac{Inflow_t-Outflow_t}{Reserve_t+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验链上净流入压力因子对后续收益、波动或流动性状态的解释能力。 |
| 86 | 长期趋势因子 | 商品期货 / CTA | `F_{LT,t}=T_{500,t}-T_{200,t}` | Construct from paper-defined data with causal lagging, normalize for risk, then rank or t… |
| 87 | 高频收益尖峰因子 | 通用 / 跨资产 | `\frac{\|r_t\|^4}{(\sigma_t+1)^4}_{96}` | 高频收益尖峰因子能够把论文中的高频行为映射为下一时段可检验的方向或风险暴露。 |

## 日频 (Daily)（411 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 12-2 动量指标 | A股 / 股票 | `MOM = \frac{P_t - P_{t-250}}{P_{t-250}} - \frac{P_t - P_{t-20}}{P_{t-20}}` | 动量指标通过比较长期和短期价格来捕捉长期价格动量效应，预期标的在长期趋势中呈正向收益特征。 |
| 2 | 151策略：Alpha组合交互因子 | A股 / 股票 | `B^{89}_t=\alpha^{mom}_t+\alpha^{value}_t-\lambda\alpha^{risk}_t` | 将动量、价值与风险Alpha按可调惩罚系数组合，得到可执行的多信号横截面排序。 |
| 3 | 151策略：ETF均值回归 | ETF / 基金 | `z_{i,t}=\frac{R_{i,t}-\bar R_i}{\sigma_i},\\s_{i,t}=-z_{i,t}` | 151策略：ETF均值回归通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 4 | 151策略：ETF均线过滤动量 | ETF / 基金 | `\mathrm{MA}_T(t)=\frac{1}{T}\sum_{k=0}^{T-1}P_{t-k},\\\mathrm{Signal}_t=\mathbb{I}(P_t>\mathrm{MA}_{T\prime}(t` | 151策略：ETF均线过滤动量通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 5 | 151策略：FX Carry | 通用 / 跨资产 | `\mathrm{Carry}=r_d-r_f` | 151策略：FX Carry通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 6 | 151策略：FX HP滤波均线 | 通用 / 跨资产 | `\mathrm{Signal}_t=\mathbb{I}(\mathrm{MA}_{T_1}(\tilde P_t)>\mathrm{MA}_{T_2}(\tilde P_t)),\\\tilde P_t=\mathrm` | 151策略：FX HP滤波均线通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 7 | 151策略：FX三角套利 | 通用 / 跨资产 | `\mathrm{TriArb}=\ln S_{AB}+\ln S_{BC}+\ln S_{CA}` | 151策略：FX三角套利通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 8 | 151策略：FX高减低Carry | 通用 / 跨资产 | `D(t,T)=s(t)-f(t,T)` | 151策略：FX高减低Carry通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 9 | 151策略：KNN价格特征预测因子 | 通用 / 跨资产 | `B^{64}_t=\frac{1}{k}\sum_{j\in\mathcal N_k(x_t)}R_{t+1}^{(j)}` | 用当前技术特征的k个近邻样本下一期收益均值预测标的方向，形成可执行的机器学习信号。 |
| 10 | 151策略：KNN成交量特征因子 | 通用 / 跨资产 | `B^{65}_t=\operatorname{median}_{j\in\mathcal N_k(v_t)}R_{t+1}^{(j)}` | 以成交量特征向量寻找历史近邻并取其下一期收益中位数，降低异常样本对预测的影响。 |
| 11 | 151策略：VIX期货基差 | 商品期货 / CTA / 股指期货 / 期权 | `\mathrm{Basis}_t=F^{VIX}_t-VIX_t` | 151策略：VIX期货基差通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 12 | 151策略：VXX与VIX期货对冲 | 商品期货 / CTA / 股指期货 / 期权 | `\mathbf w=\frac{\Sigma^{-1}\mathbf c}{\mathbf 1^{\mathsf T}\Sigma^{-1}\mathbf c}` | 151策略：VXX与VIX期货对冲通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 13 | 151策略：保护性看涨损益因子 | 商品期货 / CTA | `\Pi^{2}_t=(S_t-S_0)+(K-S_t)^+-C_t` | 该因子把空头标的与看涨期权组合成保护性看涨结构，量化下跌保护成本和上行敞口的合成支付。 |
| 14 | 151策略：债券Barbell组合 | 债券 / 利率 | `w_1+w_2=1,\\T_{\mathrm{barbell}}=w_1T_1+w_2T_2` | 151策略：债券Barbell组合通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 15 | 151策略：债券Bullet组合 | 债券 / 利率 | `P(t,T)=\sum_{k=1}^{n}\frac{C_k}{(1+Y(t,T))^{T_k}}` | 151策略：债券Bullet组合通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 16 | 151策略：债券免疫 | 债券 / 利率 | `\sum_iP_i=P,\\\sum_iP_iD_i=PD` | 151策略：债券免疫通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 17 | 151策略：债券梯形组合 | 债券 / 利率 | `w_i=\frac{1}{N},\\P_{\mathrm{ladder}}=\sum_{i=1}^{N}w_iP(t,T_i)` | 151策略：债券梯形组合通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 18 | 151策略：单组均值回归因子 | 通用 / 跨资产 | `B^{62}_t=-\frac{P_t-\bar P_{t,T}}{\sigma_{t,T}}` | 将价格相对T期均值的偏离标准化后取负，构造单组资产的均值回归信号。 |
| 19 | 151策略：双ETN波动率carry | 通用 / 跨资产 | `\mathrm{Carry}=\frac{F_1-F_2}{F_2}` | 151策略：双ETN波动率carry通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 20 | 151策略：合成远期多头因子 | 商品期货 / CTA | `\Pi^{7}_t=C_t-P_t+K e^{-rT}-S_t` | 用同执行价看涨减看跌并加入贴现执行价，重建远期多头的定价偏离，因子反映合成远期与现货之间的基差。 |
| 21 | 151策略：合成远期空头因子 | 商品期货 / CTA | `\Pi^{8}_t=P_t-C_t+S_t-K e^{-rT}` | 用看跌减看涨并反向加入现货和贴现执行价，形成合成远期空头的套利价差，方向与多头因子相反。 |
| 22 | 151策略：多组均值回归排序因子 | 通用 / 跨资产 | `B^{63}_{i,t}=-z(P_{i,t}-\bar P_{i,t,T})` | 在多个资产组内分别标准化价格偏离并排序，避免组间尺度差异对反转信号的干扰。 |
| 23 | 151策略：指数现金套利 | A股 / 股票 | `\mathrm{Basis}_t=F_t-S_t e^{r(T-t)}` | 151策略：指数现金套利通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 24 | 151策略：支撑阻力 | 通用 / 跨资产 | `\mathrm{Signal}_t=\begin{cases}1,&P_t\ge R_t\\-1,&P_t\le S_t\\0,&S_t<P_t<R_t\end{cases}` | 151策略：支撑阻力通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 25 | 151策略：收益率曲线滚降 | 债券 / 利率 | `\mathrm{RollDown}=Y(t,T)-Y(t+\Delta t,T-\Delta t)` | 151策略：收益率曲线滚降通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 26 | 151策略：方差互换实现方差因子 | 商品期货 / CTA | `B^{79}_t=F\sum_{u=1}^{T}R_u^2-K_{var}` | 用对数收益平方和年化得到实现方差，再减去方差执行水平，形成无需持续Delta对冲的波动信号。 |
| 27 | 151策略：期权保护性看跌 | 股指期货 / 期权 / 通用 / 跨资产 | `\mathrm{Payoff}_T=S_T+\max(K-S_{T,0})` | 151策略：期权保护性看跌通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 28 | 151策略：期权跨式组合 | 股指期货 / 期权 / 通用 / 跨资产 | `\mathrm{Payoff}_T=\max(S_T-K,0)+\max(K-S_{T,0})` | 151策略：期权跨式组合通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 29 | 151策略：期货交叉对冲 | 商品期货 / CTA | `h^*=\frac{\mathrm{Cov}(\Delta S,\Delta F)}{\mathrm{Var}(\Delta F)}` | 151策略：期货交叉对冲通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 30 | 151策略：期货日历价差 | 商品期货 / CTA | `\mathrm{Spread}_t=F_{t,T_1}-F_{t,T_2}` | 151策略：期货日历价差通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 31 | 151策略：期货趋势动量 | 商品期货 / CTA | `\mathrm{Signal}_t=\operatorname{sign}\left(\sum_{k=1}^{T}R_{t-k}\right)` | 151策略：期货趋势动量通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 32 | 151策略：杠杆ETF漂移因子 | ETF / 基金 / 通用 / 跨资产 | `B^{71}_t=\log(L^{+}_t/L^{+}_0)+\log(L^{-}_t/L^{-}_0)` | 将同指数正向和反向杠杆ETF的累计对数收益相加，捕捉每日复位造成的长期漂移。 |
| 33 | 151策略：波动率偏度风险逆转因子 | 商品期货 / CTA | `B^{78}_t=\sigma^{put}_{OTM,t}-\sigma^{call}_{OTM,t}` | 以相同距离的虚值看跌与看涨隐含波动率差刻画波动率偏度，捕捉下行保险溢价。 |
| 34 | 151策略：波动率风险溢价 | 通用 / 跨资产 | `\mathrm{VRP}_t=\sigma_{\mathrm{impl},t}-\sigma_{\mathrm{real},t}` | 151策略：波动率风险溢价通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 35 | 151策略：熊市看涨价差衰减因子 | 商品期货 / CTA | `\Pi^{5}_t=-(S_t-K_1)^++(S_t-K_2)^++C_t` | 卖出低执行价看涨并买入高执行价看涨，收益在横盘或下跌时占优，公式显式保留有限损失与时间价值收入。 |
| 36 | 151策略：熊市看涨阶梯尾部因子 | 商品期货 / CTA | `\Pi^{13}_t=-(S_t-K_1)^++(S_t-K_2)^+-(S_t-K_3)^++C_t` | 用三档看涨期权搭建偏空阶梯，先收取信用再牺牲极端上行，因子适合表达下跌或横盘预期。 |
| 37 | 151策略：熊市看跌价差保护因子 | 商品期货 / CTA | `\Pi^{6}_t=-(K_1-S_t)^++(K_2-S_t)^+-D_t` | 买入高执行价看跌并卖出低执行价看跌，以净借记换取下行区间的收益，适合把方向性看空转为有限风险信号。 |
| 38 | 151策略：熊市看跌阶梯尾部因子 | 商品期货 / CTA | `\Pi^{14}_t=-(K_1-S_t)^++(K_2-S_t)^+-(K_3-S_t)^+-D_t` | 以三档看跌形成偏空阶梯，净借记换取中段下跌收益，同时量化极端下跌的再度暴露。 |
| 39 | 151策略：牛市看涨价差斜率因子 | 商品期货 / CTA | `\Pi^{3}_t=(S_t-K_1)^+-(S_t-K_2)^+-D_t` | 买入低执行价看涨并卖出高执行价看涨，以有限借记表达对温和上涨区间的暴露，并将两端执行价差纳入因子。 |
| 40 | 151策略：牛市看涨阶梯尾部因子 | 商品期货 / CTA | `\Pi^{11}_t=(S_t-K_1)^+-(S_t-K_2)^++(S_t-K_3)^+-D_t` | 在低执行价买入、较高执行价卖出并再买入更高执行价看涨，构造带右尾敞口的阶梯支付并保留净成本。 |
| 41 | 151策略：牛市看跌价差信用因子 | 商品期货 / CTA | `\Pi^{4}_t=-(K_1-S_t)^++(K_2-S_t)^++C_t` | 卖出较高执行价看跌并买入较低执行价看跌，使用净信用刻画偏多且有下方风险边界的收益。 |
| 42 | 151策略：牛市看跌阶梯尾部因子 | 商品期货 / CTA | `\Pi^{12}_t=-(K_1-S_t)^++(K_2-S_t)^+-(K_3-S_t)^++C_t` | 以三档看跌期权形成牛市阶梯，因子同时记录下行保护、信用收入和极端尾部损失的非对称结构。 |
| 43 | 151策略：看涨对角价差期限斜率因子 | 商品期货 / CTA | `\Pi^{17}_t=C(K_{2,T,2})_t-C(K_{1,T,1})_t-D_t` | 对角价差同时改变执行价和到期日，因子用两项看涨价格差提取期限斜率及执行价移动带来的收益。 |
| 44 | 151策略：看涨日历价差时间价值因子 | 商品期货 / CTA | `\Pi^{15}_t=C^{long}_t-C^{short}_t-D_t` | 买入较长期同执行价看涨并卖出短期看涨，利用短期时间价值衰减和到期附近的峰值支付构造日历因子。 |
| 45 | 151策略：看跌对角价差期限斜率因子 | 商品期货 / CTA | `\Pi^{18}_t=P(K_{1,T,1})_t-P(K_{2,T,2})_t-D_t` | 对角看跌价差改变执行价和期限，因子测量近端保护价值与远端看跌价值的相对定价偏离。 |
| 46 | 151策略：看跌日历价差时间价值因子 | 商品期货 / CTA | `\Pi^{16}_t=P^{long}_t-P^{short}_t-D_t` | 买入较长期看跌并卖出短期同执行价看跌，因子隔离期限结构中的时间价值差和短腿到期附近的曲率。 |
| 47 | 151策略：短宽跨式收敛因子 | 商品期货 / CTA | `\Pi^{22}_t=D_t-C(K_2)_t-P(K_1)_t` | 卖出两侧虚值期权收取净信用，因子在价格保持区间内时获得时间价值，适合表达隐含波动回落。 |
| 48 | 151策略：短风险逆转偏度因子 | 商品期货 / CTA | `\Pi^{10}_t=P^{OTM}_t-C^{OTM}_t` | 卖出虚值看涨并买入虚值看跌，反向提取风险逆转价差，收益依赖偏度收敛和下行保护需求变化。 |
| 49 | 151策略：统计套利协方差风险因子 | 通用 / 跨资产 | `B^{67}_t=\sqrt{w^\top C_t w}` | 用组合权重与样本协方差矩阵计算预期波动，作为统计套利中的风险控制因子。 |
| 50 | 151策略：统计套利期望收益因子 | 通用 / 跨资产 | `B^{66}_t=\sum_{i=1}^{N}w_iE_i-\lambda\sum_{i,j}w_iC_{ij}w_j` | 在统计套利组合中以预期收益减协方差风险惩罚作为目标，提取风险调整后的横截面机会。 |
| 51 | 151策略：统计套利美元中性因子 | 通用 / 跨资产 | `B^{68}_t=\sum_{i=1}^{N}w_iD_i` | 将每个标的美元持仓求和并约束为零，得到统计套利组合的美元中性偏离度。 |
| 52 | 151策略：覆盖看涨收益因子 | 商品期货 / CTA | `\Pi^{1}_t=(S_t-K)^+-(S_t-S_0)+C_t` | 以持有标的并卖出虚值看涨期权的到期支付构造收益因子，捕捉权利金收入与上涨封顶之间的非线性权衡。 |
| 53 | 151策略：配对交易 | A股 / 股票 | `z_t=\frac{\epsilon_t-\bar\epsilon}{\sigma_\epsilon},\\\epsilon_t=\ln P_A(t)-\beta\ln P_B(t)` | 151策略：配对交易通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 54 | 151策略：长Guts内在波动因子 | 商品期货 / CTA | `\Pi^{21}_t=C(K_1)_t+P(K_2)_t-D_t` | 长Guts使用不同执行价的实值看涨和看跌，因子比宽跨式更接近现价并放大内在波动敏感度。 |
| 55 | 151策略：长宽跨式尾部因子 | 商品期货 / CTA | `\Pi^{20}_t=C(K_2)_t+P(K_1)_t-D_t` | 买入不同执行价的虚值看涨和看跌，因子记录低成本获取双尾跳跃暴露的支付结构。 |
| 56 | 151策略：长跨式波动爆发因子 | 商品期货 / CTA | `\Pi^{19}_t=C^{ATM}_t+P^{ATM}_t-D_t` | 买入同执行价平值看涨与看跌，以总权利金衡量市场对大幅波动的定价，适合捕捉实现波动超过隐含波动的阶段。 |
| 57 | 151策略：长风险逆转偏度因子 | 商品期货 / CTA | `\Pi^{9}_t=C^{OTM}_t-P^{OTM}_t` | 买入虚值看涨并卖出虚值看跌，以两侧权利金差测量风险逆转偏度，适合捕捉右尾需求相对左尾的变化。 |
| 58 | 1年波动率缩放收益因子 | 通用 / 跨资产 | `r_{t-252:t}/\sigma_t` | 1年波动率缩放收益因子通过波动率标准化收益，刻画风险调整后的动量强度，并检验其对未来收益的解释能力。 |
| 59 | 1日波动率缩放收益因子 | 通用 / 跨资产 | `r_{t-1:t}/\sigma_t` | 1日波动率缩放收益因子通过波动率标准化收益，刻画风险调整后的动量强度，并检验其对未来收益的解释能力。 |
| 60 | 1月波动率缩放收益因子 | 通用 / 跨资产 | `r_{t-21:t}/\sigma_t` | 1月波动率缩放收益因子通过波动率标准化收益，刻画风险调整后的动量强度，并检验其对未来收益的解释能力。 |
| 61 | 20日均线 | A股 / 股票 | `x_t > \text{MA}_{20}(x_t)` | 当价格站上20日均线时，表明长期趋势转多，该因子捕捉价格相对于长期均线的突破信号。 |
| 62 | 20日滚动标准差 | A股 / 股票 | `\sigma_t = \sqrt{\frac{1}{20} \sum_{i=t-19}^{t} (r_i - \bar{r})^2} \bar{r} = \frac{1}{20} \sum_{i=t-19}^{t} r_` | 当市场波动性增加时，20日滚动标准差因子值上升，反之则下降。 |
| 63 | 3月波动率缩放收益因子 | 通用 / 跨资产 | `r_{t-63:t}/\sigma_t` | 3月波动率缩放收益因子通过波动率标准化收益，刻画风险调整后的动量强度，并检验其对未来收益的解释能力。 |
| 64 | 50日动量指标因子 | 通用 / 跨资产 | `m_t=\mathbf{1}\{P_t/P_{t-50}>1\}` | 50日动量指标因子通过公式刻画Forecast-to-Fill: Benchmark-Neutral Alpha and Billion-Dollar Capacity in G… |
| 65 | 5日均线突破 | A股 / 股票 | `y = \mathbb{I}(\text{价格} > \text{5日均线})` | 当价格站上5日均线时，表明短期趋势转多，因子值为正；否则为负。 |
| 66 | 6月波动率缩放收益因子 | 通用 / 跨资产 | `r_{t-126:t}/\sigma_t` | 6月波动率缩放收益因子通过波动率标准化收益，刻画风险调整后的动量强度，并检验其对未来收益的解释能力。 |
| 67 | A/H对冲指数 | A股 / 股票 / 港股 / 港股通 | `S_t = \frac{R_{A,t} - R_{H,t}}{\sigma_t} \times 100\%` | 当A股相对港股处于超跌状态时，预期A股相对于港股将出现短期反弹或上涨趋势。 |
| 68 | ADX二十日变化因子 | A股 / 股票 / 商品期货 / CTA | `A^{chg20}_t=ADX^{20}_t-ADX^{20}_{t-1}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验ADX二十日变化因子对后续收益、波动或流动性状态的解释能力。 |
| 69 | ADX二十日趋势强度因子 | A股 / 股票 / 商品期货 / CTA | `A^{20}_t=\frac{1}{20}\sum_{k=0}^{19}ADX_{t-k}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验ADX二十日趋势强度因子对后续收益、波动或流动性状态的解释能力。 |
| 70 | ADX强趋势过滤旗标因子 | A股 / 股票 / 商品期货 / CTA | `A^{flag}_t=\mathbf{1}\{ADX^{20}_t>25\}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验ADX强趋势过滤旗标因子对后续收益、波动或流动性状态的解释能力。 |
| 71 | ATR网格步长因子 | 通用 / 跨资产 | `\alpha_{53}ATR_{53,t}^{14}` | ATR网格步长因子能够将来源文档中的步长系数、平均真实波幅、时点信息转化为可回测信号。 |
| 72 | ATR网格触发距离因子 | 通用 / 跨资产 | `\frac{\|P_{54,t}-P_{54,last}\|}{ATR_{54,t}^{20}}` | ATR网格触发距离因子能够将来源文档中的当前价格、上次成交价、20日ATR信息转化为可回测信号。 |
| 73 | Alpha158 一日远期收益因子 | A股 / 股票 / 商品期货 / CTA | `Q^{158,fwd}_t=\frac{C_{t+2}}{C_{t+1}}-1` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Alpha158 一日远期收益因子对后续收益、波动或流动性状态的解释能力。 |
| 74 | Alpha158 年份漂移因子 | A股 / 股票 / 商品期货 / CTA | `Q^{158,year}_t=\frac{\operatorname{year}(t)-2000}{30}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Alpha158 年份漂移因子对后续收益、波动或流动性状态的解释能力。 |
| 75 | Alpha158 星期编码因子 | A股 / 股票 / 商品期货 / CTA | `Q^{158,dow}_t=\frac{\operatorname{dow}(t)}{6}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Alpha158 星期编码因子对后续收益、波动或流动性状态的解释能力。 |
| 76 | Alpha158 月份周期因子 | A股 / 股票 / 商品期货 / CTA | `Q^{158,mon}_t=\sin\left(2\pi\frac{\operatorname{month}(t)}{12}\right)` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Alpha158 月份周期因子对后续收益、波动或流动性状态的解释能力。 |
| 77 | Alpha191 五日收益 | 通用 / 跨资产 | `C_t/C_{t-5}-1` | 五日收盘收益作为价格行为因子，直接衡量短期强弱。 |
| 78 | Alpha191 特质波动率 | 通用 / 跨资产 | `std(ε_t), ε=r-β_M M-β_S S-β_V V` | 回归剔除大盘和风格暴露后，用残差波动衡量个股特质风险。 |
| 79 | Alpha191 量价背离 | 通用 / 跨资产 | `-corr(ΔV_{t-5:t}, r_{t-5:t})` | 成交量变化与收益相关性取负，量价越同步得分越低，背离得分更高。 |
| 80 | BDT瞬时波动率因子 | 商品期货 / CTA / 债券 / 利率 | `BDT^{vol}_t=\sqrt{p_t(1-p_t)}\,(u_t-d_t)/\sqrt{\Delta t}` | 以树节点概率和上下跳幅计算瞬时利率波动率，提取期限结构中快速上升后回落的波动形态。 |
| 81 | BDT零息债市场价值偏离因子 | 商品期货 / CTA / 债券 / 利率 | `BDT^{gap}_t=\exp[-(T-t)Y_t(T)]-B^{market}_t` | 比较BDT树计算的零息债理论价格与市场价格，形成利率期限结构的定价偏离并捕捉均值回归。 |
| 82 | BDT风险中性上行概率因子 | 商品期货 / CTA / 债券 / 利率 | `BDT^{q}_t=\frac{B^{u}_t/B_t-d}{u-d}` | 由上行和下行节点债券价格与树的上下乘数反推出风险中性上行概率，刻画利率树的定价倾向。 |
| 83 | Buffer期权下行缓冲因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\max\left(0,\frac{K_{41}-S_{41,t}}{S_{41,t}}\right)-\pi_{41,t}` | Buffer期权下行缓冲因子能够将来源文档中的保护执行价、标的价格、权利金信息转化为可回测信号。 |
| 84 | Buffer期权剩余收益空间因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\frac{K^{cap}_{42}-S_{42,t}}{S_{42,t}}\mathbf{1}\{S_{42,t}<K^{cap}_{42}\}` | Buffer期权剩余收益空间因子能够将来源文档中的收益上限、标的价格、时点信息转化为可回测信号。 |
| 85 | CTA 截面动量 | 商品期货 / CTA | `rank(r_{i,n})-mean_i rank(r_{i,n})` | 在品种间按n期收益排序，多空最强与最弱品种。 |
| 86 | CTA 时序动量 | 商品期货 / CTA | `TSM=sign(r_{t,n})·\|r_{t,n}\|` | 按单品种自身过去n期收益决定多空方向，趋势延续时获利。 |
| 87 | CTA 趋势突破 | 商品期货 / CTA | `B_t = \mathbf{1}\left(P_t > \max_{u=t-n}^{t-1}P_u\right) - \mathbf{1}\left(P_t < \min_{u=t-n}^{t-1}P_u\right)` | 价格突破过去区间高低点触发开仓，配合止损退出。 |
| 88 | CTA回撤过滤器 | 商品期货 / CTA | `DD_t=\frac{P_t-\max_{u\le t}P_u}{\max_{u\le t}P_u}` | CTA回撤过滤器通过公式刻画量化CTA因子研究：框架比代码重要100倍中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 89 | CTA均线交叉 | 商品期货 / CTA | `Cross_t=\mathbf{1}(EMA_s(P_t)>EMA_l(P_t))` | 短期均线上穿长期均线时产生趋势信号。 |
| 90 | CTA多品种相关性惩罚因子 | 商品期货 / CTA | `\frac{R_{59,t}^{CTA}}{1+\lambda_{59}\bar{\rho}_{59,t}}` | CTA多品种相关性惩罚因子能够将来源文档中的CTA收益、平均相关、惩罚系数信息转化为可回测信号。 |
| 91 | CTA波动率目标仓位因子 | 商品期货 / CTA | `\frac{\sigma_{58}^{target}}{\sigma_{58,t}^{real}+\epsilon_{58}}\operatorname{sign}(R_{58,t}^{trend})` | CTA波动率目标仓位因子能够将来源文档中的目标波动率、实现波动率、趋势收益信息转化为可回测信号。 |
| 92 | CTA趋势信号一致性因子 | 商品期货 / CTA | `\frac{1}{4}\sum_{m\in\{10,20,60,120\}}\operatorname{sign}(EMA_{57,t}^{m}-EMA_{57,t}^{2m})` | CTA趋势信号一致性因子能够将来源文档中的短均线、窗口集合、方向函数信息转化为可回测信号。 |
| 93 | CTA趋势反转过滤因子 | 商品期货 / CTA | `\mathbf{1}\{\|R_{60,t}^{5d}\|>q_{60,0.8}\}\mathbf{1}\{R_{60,t}^{20d}R_{60,t}^{5d}<0\}` | CTA趋势反转过滤因子能够将来源文档中的短期收益、中期收益、阈值信息转化为可回测信号。 |
| 94 | CTA趋势强度 | 商品期货 / CTA | `Trend_t=\frac{EMA_s(P_t)-EMA_l(P_t)}{EMA_l(P_t)}` | 短长均线差相对长期均线的趋势强度指标。 |
| 95 | DIF上行斜率因子 | A股 / 股票 / 商品期货 / CTA | `M^{slope}_t=DIF_t-DIF_{t-1}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验DIF上行斜率因子对后续收益、波动或流动性状态的解释能力。 |
| 96 | DRet-NRet 因子：日内收益减隔夜收益 | A股 / 股票 | `\text{DRet-NRet} = \frac{(C_{\text{今}} - O_{\text{今}})}{C_{\text{昨}}} - \frac{(O_{\text{今}} - C_{\text{昨}})}{C` | DRet-NRet 因子通过计算日内收益率减去隔夜收益率，旨在捕捉开盘后的真实价格变化，以统一反转型日内收益与动量型隔夜收益。该因子利用开盘价、收盘价、最高价和最低价等关键价格信… |
| 97 | EMA对数价格因子 | 通用 / 跨资产 | `\tilde y_t=\lambda\tilde y_{t-1}+(1-\lambda)y_t` | EMA对数价格因子通过公式刻画Forecast-to-Fill: Benchmark-Neutral Alpha and Billion-Dollar Capacity in G… |
| 98 | EMA滞后因子 | 通用 / 跨资产 | `\operatorname{lag}(M_{E\alpha})=\tau(1-\alpha)/\alpha` | EMA滞后因子通过公式刻画A bounded operator approach to technical indicators without lag中的可观测市场现象，并用于… |
| 99 | EMA递归水平因子 | 通用 / 跨资产 | `y_0=x_0,\ y_n=\alpha x_n+(1-\alpha)y_{n-1}` | EMA递归水平因子通过公式刻画A bounded operator approach to technical indicators without lag中的可观测市场现象，并… |
| 100 | ERFS10相对流量冲击因子 | A股 / 股票 | `ETF 净申购份额𝑒,𝑡 \times PCF 成分股数量𝑖,𝑒,𝑡 \div 最小申购赎回单位𝑒,𝑡` | ETF净申购或赎回活动通过PCF清单影响个股交易需求，形成被动交易压力，导致个股价格偏离基本面。 |
| 101 | ETF一日资金流因子 | ETF / 基金 | `Flow_{77,t}^{1d}/AUM_{77,t}` | ETF一日资金流因子能够将来源文档中的一日流入、基金规模、时点信息转化为可回测信号。 |
| 102 | ETF五日资金流趋势因子 | ETF / 基金 | `\frac{Flow_{78,t}^{5d}-Flow_{78,t-5}^{5d}}{\|AUM_{78,t}\|+\epsilon_{78}}` | ETF五日资金流趋势因子能够将来源文档中的五日流入、前期五日流入、基金规模信息转化为可回测信号。 |
| 103 | ETF净流入相对流通盘因子 | ETF / 基金 | `\frac{NF_{13,t}}{MC_{13,t}+\epsilon_{13}}` | ETF净流入相对流通盘因子能够将来源文档中的净流入、流通市值、平滑项信息转化为可回测信号。 |
| 104 | ETF多周期流入一致性因子 | ETF / 基金 | `\mathbf{1}\{F_{79,t}^{1d}>0\}+\mathbf{1}\{F_{79,t}^{5d}>0\}+\mathbf{1}\{F_{79,t}^{20d}>0\}` | ETF多周期流入一致性因子能够将来源文档中的一日流入、五日流入、二十日流入信息转化为可回测信号。 |
| 105 | ETF网格中枢偏离因子 | ETF / 基金 | `\frac{P_{93,t}-P_{93}^{grid}}{P_{93}^{grid}+\epsilon_{93}}` | ETF网格中枢偏离因子能够将来源文档中的ETF价格、网格中枢、平滑项信息转化为可回测信号。 |
| 106 | ETF网格库存偏离因子 | ETF / 基金 | `\frac{Q_{55,t}-Q_{55}^{target}}{Q_{55}^{max}-Q_{55}^{min}+\epsilon_{55}}` | ETF网格库存偏离因子能够将来源文档中的当前持仓、目标持仓、上限持仓信息转化为可回测信号。 |
| 107 | ETF网格波动带宽因子 | ETF / 基金 | `\frac{U_{94,t}^{grid}-L_{94,t}^{grid}}{P_{94,t}}` | ETF网格波动带宽因子能够将来源文档中的网格上界、网格下界、ETF价格信息转化为可回测信号。 |
| 108 | ETF规模约束资金流因子 | ETF / 基金 | `\frac{I_{7,t}}{S_{7,t}^{0.5}+\epsilon_{7}}` | ETF规模约束资金流因子能够将来源文档中的净流入、基金规模、平滑项信息转化为可回测信号。 |
| 109 | ETF资金流与持仓变化背离因子 | ETF / 基金 | `\frac{\Delta NF_{16,t}}{\|NF_{16,t-1}\|+\epsilon_{16}}-\frac{\Delta H_{16,t}}{\|H_{16,t-1}\|+\epsilon_{16}}` | ETF资金流与持仓变化背离因子能够将来源文档中的净流入变化、前日净流入、持仓变化信息转化为可回测信号。 |
| 110 | ETF资金流规模弹性因子 | ETF / 基金 | `\frac{\partial Flow_{80,t}}{\partial AUM_{80,t}}\approx\frac{Flow_{80,t}-Flow_{80,t-1}}{AUM_{80,t}-AUM_{80,t-1` | ETF资金流规模弹性因子能够将来源文档中的资金流、基金规模、平滑项信息转化为可回测信号。 |
| 111 | KPLUS 因子：结合PLUS20与隔夜收益率的选股因子 | A股 / 股票 | `\text{KPLUS} = \text{PLUS} - \text{NRet} = \frac{(2C_{\text{今}} - H_{\text{今}} - L_{\text{今}}) - (O_{\text{今}}` | KPLUS 因子通过结合PLUS20因子与隔夜收益率，旨在捕捉更纯粹的影线差信息。该因子通过比较收盘价相对日内高低点的位置，并减去隔夜收益率，以实现反转与动量信号的互补。 |
| 112 | Kyle价格冲击因子（Lambda） | A股 / 股票 | `\lambda_t = \frac{p_t - p_{t-W}}{\sum_{\tau=t-W+1}^{t} b_\tau V_\tau}` | 当交易活动增加时，价格变动的幅度会相应增加，表明交易活动对价格的影响。 |
| 113 | K线吞没形态 | 通用 / 跨资产 | `E_t = \\mathbf{1}(Body_t=1)` | 当日实体完全吞没前一日实体，作为反转候选信号。 |
| 114 | K线形态统计检验 | 通用 / 跨资产 | `IR = \frac{\operatorname{mean}(s_t r_{t+1})}{\operatorname{std}(s_t r_{t+1})}` | 用样本外信息比率检验形态信号是否有稳定预测力。 |
| 115 | K线锤子线 | 通用 / 跨资产 | `lower_shadow≫body, close≈high` | 下影线长且收盘接近高点，描述下跌后的反转形态。 |
| 116 | MACD价格顶背离因子 | A股 / 股票 / 商品期货 / CTA | `M^{div}_t=\mathbf{1}\{C_t>C_{t-k}\}-\mathbf{1}\{MACD_t\le MACD_{t-k}\}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验MACD价格顶背离因子对后续收益、波动或流动性状态的解释能力。 |
| 117 | MACD信号线斜率因子（DEA） | A股 / 股票 / 商品期货 / CTA | `M^{DEA}_t=0.8\,DEA_{t-1}+0.2\,DIF_t` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验MACD信号线斜率因子（DEA）对后续收益、波动或流动性状态的解释能力。 |
| 118 | MACD动量输入因子 | 通用 / 跨资产 | `M_t(S,L)=EMA_S(P_t)-EMA_L(P_t)` | MACD动量输入因子通过公式刻画Slow Momentum with Fast Reversion: A Trading Strategy Using Deep Learning… |
| 119 | MACD快慢线差因子（DIF） | A股 / 股票 / 商品期货 / CTA | `M^{DIF}_t=EMA_{12,t}-EMA_{26,t}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验MACD快慢线差因子（DIF）对后续收益、波动或流动性状态的解释能力。 |
| 120 | MACD技术特征因子 | 通用 / 跨资产 | `M_t(S,L)=EMA_S(P_t)-EMA_L(P_t)` | MACD技术特征因子通过公式刻画Trading with the Momentum Transformer: An Intelligent and Interpretable A… |
| 121 | MACD柱线正值旗标因子 | A股 / 股票 / 商品期货 / CTA | `M^{pos}_t=\mathbf{1}\left\{2(DIF_t-DEA_t)>0\right\}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验MACD柱线正值旗标因子对后续收益、波动或流动性状态的解释能力。 |
| 122 | Nyquist移动平均因子 | 通用 / 跨资产 | `N_{p_{1,p,2}}=(1+a)M_{w_1}-aM_{w_2}\circ M_{w_1},\ a=(p_1-1)/(p_2-1)` | Nyquist移动平均因子通过公式刻画A bounded operator approach to technical indicators without lag中的可观测市场… |
| 123 | PC3 主成分因子 | 债券 / 利率 | `PC3 = \sum_{i=2}^{30} \lambda_i \cdot r_i` | PC3 主成分因子代表美债收益率曲线的曲率，当收益率曲线曲率变化时，预期标的在日度周期呈特定收益特征。 |
| 124 | PCR看跌看涨比率 | A股 / 股票 / 股指期货 / 期权 | `PCR = \frac{\text{看跌期权交易量或持仓量}}{\text{看涨期权交易量或持仓量}}` | 当保护需求上升时，看跌期权交易量或持仓量相对看涨期权增加，表明投资者对市场风险的担忧加剧，可能预示着市场即将出现修复机会或防守压力。 |
| 125 | PE估值分位 | A股 / 股票 | `\text{PE估值分位} = \frac{\text{当前PE值} - \text{历史PE最小值}}{\text{历史PE最大值} - \text{历史PE最小值}}` | 当PE估值分位较高时，市场可能处于高估状态，反之则可能处于低估状态。 |
| 126 | PLUS20 因子：全天涨跌的更好代理变量 | A股 / 股票 | `\text{PLUS} = \frac{(C_{\text{今}} - L_{\text{今}}) - (H_{\text{今}} - C_{\text{今}})}{C_{\text{昨}}} = \frac{2C_{\` | PLUS20 因子捕捉了开盘后真实发生的价格变化，反映了盘中多空力量的净强弱。该因子通过计算今日收盘价与最高价、最低价的差值，提供了比传统收益率更完整的价格路径信息。 |
| 127 | QTMRL SuperTrend距离因子 | A股 / 股票 / 商品期货 / CTA | `Q^{st}_t=\frac{C_t-(EMA_{10,t}-3ATR_{10,t})}{C_t+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验QTMRL SuperTrend距离因子对后续收益、波动或流动性状态的解释能力。 |
| 128 | QTMRL布林带位置因子 | A股 / 股票 / 商品期货 / CTA | `Q^{bbpos}_t=\frac{C_t-(SMA_{20,t}-2STD_{20,t})}{4STD_{20,t}+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验QTMRL布林带位置因子对后续收益、波动或流动性状态的解释能力。 |
| 129 | QTMRL趋势均线差因子 | A股 / 股票 / 商品期货 / CTA | `Q^{trend}_t=EMA_{20,t}-SMA_{60,t}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验QTMRL趋势均线差因子对后续收益、波动或流动性状态的解释能力。 |
| 130 | SKEW偏度指数 | A股 / 股票 / 股指期货 / 期权 | `SKEW = \text{通过期货和期权市场中的尾部风险定价信号，捕捉投资者对尾部风险的保护需求变化}` | 当市场尾部风险保护需求升温时，SKEW偏度指数将上升，预示市场风险补偿增加，可能带来修复机会；反之，当保护需求下降时，预示风险累积，可能带来防守压力。 |
| 131 | SOFR压力信号 | 商品期货 / CTA / 债券 / 利率 | `当SOFR > IORB \text{且} SOFR > EFFR \text{且} SOFR > FFRU \text{且} SOFR > OIS \text{时，} SOFR压力信号 = -1；否则，SOFR压力信号` | 当SOFR高于至少两个关键利率时，表明资金流动性趋紧，预期标的在日度周期呈负向收益特征。 |
| 132 | Sharpe损失函数 | 通用 / 跨资产 | `L(\theta)=-\sqrt{252}\,E[R_t]/\sqrt{Var(R_t)}` | Sharpe损失函数通过公式刻画Slow Momentum with Fast Reversion: A Trading Strategy Using Deep Learning… |
| 133 | Sharpe比率目标函数 | 通用 / 跨资产 | `L=-\sqrt{252}E[R]/\sqrt{Var(R)}` | Sharpe比率目标函数通过公式刻画Trading with the Momentum Transformer: An Intelligent and Interpretable… |
| 134 | TR风险度信号 | 通用 / 跨资产 | `TR_t = \frac{High_t-Low_t}{Close_t}` | 以高低价区间相对收盘价定义技术风险度TR。 |
| 135 | VWAP 交叉信号 | 通用 / 跨资产 | `s=sign(P_t-VWAP_t)` | 价格上穿/下穿VWAP形成简单日内方向信号，需配合成交量过滤。 |
| 136 | VWAP 偏离 | 通用 / 跨资产 | `z=(P_t-VWAP_t)/σ(P-VWAP)` | 价格相对VWAP的标准化偏离，极端正值可用于均值回归或趋势过滤。 |
| 137 | WMA（加权移动平均线） | 债券 / 利率 | `\sum_{i=1}^{n} w_i \cdot r_i` | 当10年期国债收益率降至WMA以下时，预期债券价格将上涨；反之，当收益率升至WMA以上时，预期债券价格将下跌。 |
| 138 | WTI收益率冲击传导因子 | 商品期货 / CTA / 债券 / 利率 | `IRF_{a,h}=\frac{\partial Y_{t+h}(a)}{\partial X_t^{shock}}` | 计算WTI期限结构冲击对未来h期国债收益率的脉冲响应，区分短暂冲击与持久冲击的债券风险。 |
| 139 | WTI收益率曲线函数回归因子 | 商品期货 / CTA / 债券 / 利率 | `Y_t(a)=\beta_0(a)+\int_{0}^{1}\beta(s,a)X_t(s)\,ds+\varepsilon_t(a)` | 用函数系数核将WTI期限结构曲线映射到国债收益率曲线，因子为给定期限a的预测收益率贡献。 |
| 140 | WTI期限结构短期潜变量因子 | 商品期货 / CTA / 债券 / 利率 | `X^{short}_t=\sum_{p=1}^{P}u_{1p}\log F_{p,t}` | 把WTI各到期合约对数价格投影到第一核主成分，提取短期波动潜变量并用于收益率联动交易。 |
| 141 | WTI期限结构长期均衡因子 | 商品期货 / CTA / 债券 / 利率 | `X^{long}_t=\sum_{p=1}^{P}u_{2p}\log F_{p,t}` | 以第二潜在因子近似WTI长期均衡价格水平，识别期货曲线整体抬升或下移对债券收益率的传导。 |
| 142 | Wilder RSI-14超买阈值因子 | 海外股票 / 期货 | `RSI_{14,t}=100-\frac{100}{1+RS_{14,t}},\quad RS_{14,t}=\frac{EMA_{14}(gain_t)}{EMA_{14}(loss_t)},\quad I_t=\ma` | 当RSI-14大于70时，预期标的在日度周期呈负向收益特征。 |
| 143 | Wilder RSI-14超卖阈值因子 | A股 / 股票 / 海外股票 / 期货 | `RSI_{14,t}=100-\frac{100}{1+RS_{14,t}},\quad RS_{14,t}=\frac{EMA_{14}(gain_t)}{EMA_{14}(loss_t)},\quad I_t=\ma` | 当RSI-14指标低于30时，预期标的资产在日度周期内将出现反转，呈现正向收益特征。 |
| 144 | Wilder RSI-2超买阈值因子 | 海外股票 / 期货 | `RSI_{2,t}=100-\frac{100}{1+RS_{2,t}},\quad RS_{2,t}=\frac{EMA_{2}(gain_t)}{EMA_{2}(loss_t)},\quad I_t=\mathbf{` | 当RSI-2指标超过90时，预期标的在日度周期呈负向收益特征。 |
| 145 | WorldQuant Alpha#001：条件波动率极值截面排序因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{rank}\left(\operatorname{tsargmax}\left(\operatorname{signedpower}\left(\left(\begin{cases} \ope` | 捕捉下跌状态下波动率冲击与价格状态切换，极大值位置靠前的股票具有不同于常态价格排序的短期反转风险。若成立，条件波动率极值截面排序的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 146 | WorldQuant Alpha#002：成交量对数变化与开盘跳幅相关因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{corr}\left(\operatorname{rank}\left(\operatorname{delta}\left(\operatorname{log}\left(\` | 识别成交量加速与日内开盘跳幅是否同步，负相关组合反映交易拥挤后的价格修正。若成立，成交量对数变化与开盘跳幅相关的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 147 | WorldQuant Alpha#003：开盘价成交量秩相关反转因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{corr}\left(\operatorname{rank}\left(\mathrm{O}\right), \operatorname{rank}\left(\mathrm` | 当高开股票同时放量时，价格与交易活跃度的联动会暴露拥挤方向，负相关信号倾向于捕捉后续均值回归。若成立，开盘价成交量秩相关反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 148 | WorldQuant Alpha#004：低点时序秩压力因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{tsrank}\left(\operatorname{rank}\left(\mathrm{L}\right), 9\right)` | 近期低点在自身历史排序中越靠前，代表下探压力或超卖状态，负号把极端低点映射为反弹方向。若成立，低点时序秩压力因子的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 149 | WorldQuant Alpha#006：开盘成交量十期相关反转因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{corr}\left(\mathrm{O}, \mathrm{V}, 10\right)` | 开盘价格和成交量的持续同向变化代表信息冲击被快速交易，负相关信号押注冲击后的回归。若成立，开盘成交量十期相关反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 150 | WorldQuant Alpha#007：超平均成交量七日动量条件因子 | A股 / 股票 / 海外股票 / 期货 | `\begin{cases} \left(-1 \cdot \operatorname{tsrank}\left(\operatorname{abs}\left(\operatorname{delta}\left(\mat` | 放量确认时对七期价格变化进行条件反转，普通成交量则输出固定负值若成立，超平均成交量七日动量条件因子的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 151 | WorldQuant Alpha#008：开盘收益乘积十期延迟差因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{rank}\left(\left(\left(\operatorname{sum}\left(\mathrm{O}, 5\right) \cdot \operatorname` | 开盘水平与近期收益共同抬升且相对十期前加速时，信号反向反映短期拥挤若成立，开盘收益乘积十期延迟差的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 152 | WorldQuant Alpha#009：五期连续涨跌条件反转因子 | A股 / 股票 / 海外股票 / 期货 | `\begin{cases} \operatorname{delta}\left(\mathrm{C}, 1\right) & \text{if } 0 < \operatorname{tsmin}\left(\opera` | 连续单边走势与混合走势采用不同处理，避免把震荡日误判成趋势若成立，五期连续涨跌条件反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 153 | WorldQuant Alpha#010：四期连续涨跌截面排序因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{rank}\left(\left(\begin{cases} \operatorname{delta}\left(\mathrm{C}, 1\right) & \text{if } 0 < \` | 短窗口连续走势的方向经过截面秩后形成可比较的反转强度若成立，四期连续涨跌截面排序的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 154 | WorldQuant Alpha#012：成交量方向驱动的收盘反转因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{sign}\left(\operatorname{delta}\left(\mathrm{V}, 1\right)\right) \cdot \left(-1 \cdot \operatorn` | 成交量扩张伴随上涨时形成反向压力，缩量下跌则对应相反仓位若成立，成交量方向驱动的收盘反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 155 | WorldQuant Alpha#013：收盘成交量协方差反转因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{rank}\left(\operatorname{cov}\left(\operatorname{rank}\left(\mathrm{C}\right), \operato` | 价格和成交活跃度的协同变化反映交易拥挤，负协方差排名指向反转若成立，收盘成交量协方差反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 156 | WorldQuant Alpha#014：收益变化与开盘成交量相关复合因子 | A股 / 股票 / 海外股票 / 期货 | `\left(-1 \cdot \operatorname{rank}\left(\operatorname{delta}\left(\mathrm{r}, 3\right)\right)\right) \cdot \op` | 收益加速与开盘量价协同共同刻画短期交易压力，乘积保留两条证据的一致性若成立，收益变化与开盘成交量相关复合的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 157 | WorldQuant Alpha#015：高点成交量相关累加反转因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{sum}\left(\operatorname{rank}\left(\operatorname{corr}\left(\operatorname{rank}\left(\m` | 高点与成交量的短期同步若持续增强，往往对应价格冲高后的回撤风险若成立，高点成交量相关累加反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 158 | WorldQuant Alpha#016：高点成交量协方差反转因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{rank}\left(\operatorname{cov}\left(\operatorname{rank}\left(\mathrm{H}\right), \operato` | 高点抬升伴随放量的协方差是冲高拥挤度的直接代理若成立，高点成交量协方差反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 159 | WorldQuant Alpha#017：收盘时序位置二阶变化与量比因子 | A股 / 股票 / 海外股票 / 期货 | `\left(\left(-1 \cdot \operatorname{rank}\left(\operatorname{tsrank}\left(\mathrm{C}, 10\right)\right)\right) \` | 价格所处历史位置、加速度和异常成交量共同决定趋势反转强度若成立，收盘时序位置二阶变化与量比的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 160 | WorldQuant Alpha#018：实体波动与开收盘相关反转因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{rank}\left(\left(\left(\operatorname{stddev}\left(\operatorname{abs}\left(\left(\mathrm` | 实体幅度与开收协同同时异常时，价格冲击更容易出现短期回归若成立，实体波动与开收盘相关反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 161 | WorldQuant Alpha#019：七期延迟收益与长期收益调节因子 | A股 / 股票 / 海外股票 / 期货 | `\left(-1 \cdot \operatorname{sign}\left(\left(\left(\mathrm{C} - \operatorname{delay}\left(\mathrm{C}, 7\right` | 短期价格回撤方向由长期累计收益状态调节，形成带长期背景的反转信号若成立，七期延迟收益与长期收益调节的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 162 | WorldQuant Alpha#020：隔夜开盘相对前日三价差因子 | A股 / 股票 / 海外股票 / 期货 | `\left(\left(-1 \cdot \operatorname{rank}\left(\left(\mathrm{O} - \operatorname{delay}\left(\mathrm{H}, 1\right` | 开盘跳空相对前日价格区间的位置能区分延续与缺口回补若成立，隔夜开盘相对前日三价差的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 163 | WorldQuant Alpha#021：均线波动带与成交量状态分支因子 | A股 / 股票 / 海外股票 / 期货 | `\begin{cases} -1 \cdot 1 & \text{if } \left(\left(\operatorname{sum}\left(\mathrm{C}, 8\right) / 8\right) + \o` | 短期均值穿越波动带且成交量异常时切换趋势方向，平稳状态给出固定方向若成立，均线波动带与成交量状态分支的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 164 | WorldQuant Alpha#022：高点量相关变化乘波动率因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \left(\operatorname{delta}\left(\operatorname{corr}\left(\mathrm{H}, \mathrm{V}, 5\right), 5\right) \` | 量价相关性变化在高波动股票上更具定价含义，负号捕捉相关性回落后的修正若成立，高点量相关变化乘波动率的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 165 | WorldQuant Alpha#023：高点突破后的二日回撤因子 | A股 / 股票 / 海外股票 / 期货 | `\begin{cases} -1 \cdot \operatorname{delta}\left(\mathrm{H}, 2\right) & \text{if } \left(\operatorname{sum}\le` | 高点相对均值突破后的继续抬升可能过热，信号押注两日回撤若成立，高点突破后的二日回撤的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 166 | WorldQuant Alpha#024：百期均线低增长回归因子 | A股 / 股票 / 海外股票 / 期货 | `\begin{cases} -1 \cdot \left(\mathrm{C} - \operatorname{tsmin}\left(\mathrm{C}, 100\right)\right) & \text{if }` | 长期价格均值增长停滞时采用区间回归，增长较快时改用短期反转若成立，百期均线低增长回归的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 167 | WorldQuant Alpha#026：成交量高点时序相关峰值因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{tsmax}\left(\operatorname{corr}\left(\operatorname{tsrank}\left(\mathrm{V}, 5\right), \` | 量与高点同步走强的近期峰值体现冲高拥挤，负信号用于回撤若成立，成交量高点时序相关峰值的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 168 | WorldQuant Alpha#028：adv低点相关与中点价偏离因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{scale}\left(\left(\left(\operatorname{corr}\left(\mathrm{ADV_{20}}, \mathrm{L}, 5\right) + \left` | 流动性与低点联动及收盘相对日内中点的位置共同刻画收盘压力若成立，adv低点相关与中点价偏离的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 169 | WorldQuant Alpha#029：嵌套价格反转与延迟收益因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{min}\left(\operatorname{product}\left(\operatorname{rank}\left(\operatorname{rank}\left(\operato` | 极端价格变化经过非线性压缩后与延迟收益共同识别复杂反转状态若成立，嵌套价格反转与延迟收益的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 170 | WorldQuant Alpha#030：三日符号一致性与成交量占比因子 | A股 / 股票 / 海外股票 / 期货 | `\left(\left(1.0 - \operatorname{rank}\left(\left(\left(\operatorname{sign}\left(\left(\mathrm{C} - \operatorna` | 连续同向日的符号结构与近期成交量集中度共同衡量短期趋势拥挤若成立，三日符号一致性与成交量占比的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 171 | WorldQuant Alpha#031：衰减价格动量与adv低点相关因子 | A股 / 股票 / 海外股票 / 期货 | `\left(\operatorname{rank}\left(\operatorname{rank}\left(\operatorname{rank}\left(\operatorname{decaylinear}\le` | 衰减后的价格加速度结合短期反转和流动性低点联动，形成复合方向若成立，衰减价格动量与adv低点相关的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 172 | WorldQuant Alpha#033：开收盘比例反转排序因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{rank}\left(\left(-1 \cdot \left(\left(1 - \left(\mathrm{O} / \mathrm{C}\right)\right)^{1}\right)` | 开盘相对收盘的日内跌幅直接表达缺口回补方向若成立，开收盘比例反转排序的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 173 | WorldQuant Alpha#034：收益波动比与一日动量双秩因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{rank}\left(\left(\left(1 - \operatorname{rank}\left(\left(\operatorname{stddev}\left(\mathrm{r},` | 短期波动收缩配合下跌或上涨动量时，信号区分拥挤反转与延续若成立，收益波动比与一日动量双秩的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 174 | WorldQuant Alpha#035：成交量与日内区间双时序秩因子 | A股 / 股票 / 海外股票 / 期货 | `\left(\operatorname{tsrank}\left(\mathrm{V}, 32\right) \cdot \left(1 - \operatorname{tsrank}\left(\left(\left(` | 放量、窄区间和弱收益的组合体现吸收或潜在反转若成立，成交量与日内区间双时序秩的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 175 | WorldQuant Alpha#037：延迟开收差与收盘相关因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{rank}\left(\operatorname{corr}\left(\operatorname{delay}\left(\left(\mathrm{O} - \mathrm{C}\righ` | 长期相关背景与当日实体方向共同刻画价格延续或反转若成立，延迟开收差与收盘相关的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 176 | WorldQuant Alpha#038：收盘时序位置与收开比例因子 | A股 / 股票 / 海外股票 / 期货 | `\left(-1 \cdot \operatorname{rank}\left(\operatorname{tsrank}\left(\mathrm{C}, 10\right)\right)\right) \cdot \` | 高位收盘且收开比偏高的股票呈现短期过热，组合取反若成立，收盘时序位置与收开比例的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 177 | WorldQuant Alpha#039：七日动量与衰减量比调节因子 | A股 / 股票 / 海外股票 / 期货 | `\left(-1 \cdot \operatorname{rank}\left(\left(\operatorname{delta}\left(\mathrm{C}, 7\right) \cdot \left(1 - \` | 短期动量在成交量异常且长期趋势不同的股票上有不同持续性若成立，七日动量与衰减量比调节的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 178 | WorldQuant Alpha#040：高点波动与成交量相关反转因子 | A股 / 股票 / 海外股票 / 期货 | `\left(-1 \cdot \operatorname{rank}\left(\operatorname{stddev}\left(\mathrm{H}, 10\right)\right)\right) \cdot \` | 高点波动扩大且放量同步时，冲高风险集中若成立，高点波动与成交量相关反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 179 | WorldQuant Alpha#043：成交量异常与七日反向动量因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{tsrank}\left(\left(\mathrm{V} / \mathrm{ADV_{20}}\right), 20\right) \cdot \operatorname{tsrank}\` | 异常成交量与中期下跌位置共同放大反弹信号若成立，成交量异常与七日反向动量的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 180 | WorldQuant Alpha#044：高点与成交量秩相关反转因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{corr}\left(\mathrm{H}, \operatorname{rank}\left(\mathrm{V}\right), 5\right)` | 高点上涨伴随放量的相关性越高，短期冲高回撤风险越大若成立，高点与成交量秩相关反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 181 | WorldQuant Alpha#045：延迟收盘均值与双相关复合因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \left(\left(\operatorname{rank}\left(\left(\operatorname{sum}\left(\operatorname{delay}\left(\mathrm{` | 价格趋势、短期量价协同与多尺度均值相关共同识别拥挤若成立，延迟收盘均值与双相关复合的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 182 | WorldQuant Alpha#046：斜率差阈值分段反转因子 | A股 / 股票 / 海外股票 / 期货 | `\begin{cases} -1 \cdot 1 & \text{if } 0.25 < \left(\left(\left(\operatorname{delay}\left(\mathrm{C}, 20\right)` | 不同斜率状态代表趋势加速、趋势反转或平稳，分段避免线性外推若成立，斜率差阈值分段反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 183 | WorldQuant Alpha#048：子行业中性化自相关动量因子 | A股 / 股票 / 海外股票 / 期货 | `\operatorname{indneutralize}\left(\left(\left(\operatorname{corr}\left(\operatorname{delta}\left(\mathrm{C}, 1` | 控制子行业暴露后，收益自相关决定短期动量强度若成立，子行业中性化自相关动量的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 184 | WorldQuant Alpha#049：斜率差负阈值一日反转因子 | A股 / 股票 / 海外股票 / 期货 | `\begin{cases} 1 & \text{if } \left(\left(\left(\operatorname{delay}\left(\mathrm{C}, 20\right) - \operatorname` | 明显下行斜率差触发固定反弹仓位，其他状态保留反转信号若成立，斜率差负阈值一日反转的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 185 | WorldQuant Alpha#051：斜率差负五个百分点阈值因子 | A股 / 股票 / 海外股票 / 期货 | `\begin{cases} 1 & \text{if } \left(\left(\left(\operatorname{delay}\left(\mathrm{C}, 20\right) - \operatorname` | 较温和的下行斜率差阈值提供比Alpha49更敏感的反弹开关若成立，斜率差负五个百分点阈值的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 186 | WorldQuant Alpha#052：低点回升与长期收益成交量确认因子 | A股 / 股票 / 海外股票 / 期货 | `\left(\left(\left(-1 \cdot \operatorname{tsmin}\left(\mathrm{L}, 5\right)\right) + \operatorname{delay}\left(\` | 低点回升、长期相对收益和放量共同确认反转的可交易性若成立，低点回升与长期收益成交量确认的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 187 | WorldQuant Alpha#053：收盘在日内区间位置变化因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{delta}\left(\left(\left(\left(\mathrm{C} - \mathrm{L}\right) - \left(\mathrm{H} - \math` | 收盘靠近高点还是低点的区间位置变化揭示短期买卖压力转折若成立，收盘在日内区间位置变化的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 188 | WorldQuant Alpha#054：高次开收盘价比形态因子 | A股 / 股票 / 海外股票 / 期货 | `\left(-1 \cdot \left(\left(\mathrm{L} - \mathrm{C}\right) \cdot \left(\mathrm{O}^{5}\right)\right)\right) / \l` | 开收盘价的高次幂放大日内位置差异，形成对极端K线形态敏感的比值若成立，高次开收盘价比形态因子的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 189 | WorldQuant Alpha#055：十二期区间位置与成交量相关因子 | A股 / 股票 / 海外股票 / 期货 | `-1 \cdot \operatorname{corr}\left(\operatorname{rank}\left(\left(\left(\mathrm{C} - \operatorname{tsmin}\left(` | 收盘区间位置与成交量的同步变化刻画突破或吸收，负号用于反转若成立，十二期区间位置与成交量相关的极端读数应在后续短持有期呈现可重复的方向性收益差。 |
| 190 | WorldQuant Alpha#056：十日收益和短期收益聚合比值与收益市值乘积的双重横截面排名 | A股 / 股票 | `(0 - (1 * (rank((sum(returns, 10) / sum(sum(returns, 2), 3))) * rank((returns * cap)))))` | Alpha#056利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 191 | WorldQuant Alpha#057：收盘价相对VWAP偏离并按三十日收盘极值位置衰减 | A股 / 股票 | `(0 - (1 * ((close - vwap) / decay_linear(rank(ts_argmax(close, 30)), 2))))` | Alpha#057利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 192 | WorldQuant Alpha#058：行业中性VWAP与成交量相关性经线性衰减后的时序排名 | A股 / 股票 | `(-1 * Ts_Rank(decay_linear(correlation(IndNeutralize(vwap, IndClass.sector), volume, 3.92795), 7.89291), 5.503` | Alpha#058利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 193 | WorldQuant Alpha#059：行业中性VWAP与成交量相关性的衰减时序排名 | A股 / 股票 | `(-1 * Ts_Rank(decay_linear(correlation(IndNeutralize(((vwap * 0.728317) + (vwap * (1 - 0.728317))), IndClass.i` | Alpha#059利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 194 | WorldQuant Alpha#060：价位区间成交量排名与收盘极值时序排名的缩放差 | A股 / 股票 | `(0 - (1 * ((2 * scale(rank(((((close - low) - (high - close)) / (high - low)) * volume)))) - scale(rank(ts_arg` | Alpha#060利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 195 | WorldQuant Alpha#061：VWAP距十六日低点的排名与VWAP和ADV180相关性排名比较 | A股 / 股票 | `(rank((vwap - ts_min(vwap, 16.1219))) < rank(correlation(vwap, adv180, 17.9282)))` | Alpha#061利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 196 | WorldQuant Alpha#062：VWAP与ADV20聚合相关性和开盘价相对中点排序关系的比较 | A股 / 股票 | `((rank(correlation(vwap, sum(adv20, 22.4101), 9.91009)) < rank(((rank(open) + rank(open)) < (rank(((high + low` | Alpha#062利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 197 | WorldQuant Alpha#063：行业中性收盘变化衰减排名减去VWAP与ADV180相关性衰减排名 | A股 / 股票 | `((rank(decay_linear(delta(IndNeutralize(close, IndClass.industry), 2.25164), 8.22237)) - rank(decay_linear(cor` | Alpha#063利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 198 | WorldQuant Alpha#064：加权开盘低价与ADV120相关性排名和中点VWAP变化排名比较 | A股 / 股票 | `((rank(correlation(sum(((open * 0.178404) + (low * (1 - 0.178404))), 12.7054), sum(adv120, 12.7054), 16.6208))` | Alpha#064利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 199 | WorldQuant Alpha#065：开盘VWAP与ADV60相关性排名和开盘距低点排名比较 | A股 / 股票 | `((rank(correlation(((open * 0.00817205) + (vwap * (1 - 0.00817205))), sum(adv60, 8.6911), 6.40374)) < rank((op` | Alpha#065利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 200 | WorldQuant Alpha#066：VWAP变化衰减排名叠加低价相对中点偏离时序排名 | A股 / 股票 | `((rank(decay_linear(delta(vwap, 3.51013), 7.23052)) + Ts_Rank(decay_linear(((((low * 0.96633) + (low * (1 - 0.` | Alpha#066利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 201 | WorldQuant Alpha#067：高价距近期低点排名的相关性幂与行业中性VWAP成交量相关性 | A股 / 股票 | `((rank((high - ts_min(high, 2.14593)))^rank(correlation(IndNeutralize(vwap, IndClass.sector), IndNeutralize(ad` | Alpha#067利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 202 | WorldQuant Alpha#068：高价与ADV15相关性时序排名和收盘低价加权变化的比较 | A股 / 股票 | `((Ts_Rank(correlation(rank(high), rank(adv15), 8.91644), 13.9333) < rank(delta(((close * 0.518371) + (low * (1` | Alpha#068利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 203 | WorldQuant Alpha#069：行业中性VWAP变化极值排名与加权收盘VWAP和ADV20相关性幂 | A股 / 股票 | `((rank(ts_max(delta(IndNeutralize(vwap, IndClass.industry), 2.72412), 4.79344))^Ts_Rank(correlation(((close * ` | Alpha#069利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 204 | WorldQuant Alpha#070：VWAP变化排名与行业中性收盘和ADV50相关性时序排名幂 | A股 / 股票 | `((rank(delta(vwap, 1.29456))^Ts_Rank(correlation(IndNeutralize(close, IndClass.industry), adv50, 17.8256), 17.` | Alpha#070利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 205 | WorldQuant Alpha#071：收盘和ADV180相关性衰减排名与低开相对VWAP偏离排名取最大 | A股 / 股票 | `max(Ts_Rank(decay_linear(correlation(Ts_Rank(close, 3.43976), Ts_Rank(adv180, 12.0647), 18.0175), 4.20501), 15` | Alpha#071利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 206 | WorldQuant Alpha#072：中高价与ADV40相关性排名除以VWAP成交量相关性衰减排名 | A股 / 股票 | `(rank(decay_linear(correlation(((high + low) / 2), adv40, 8.93345), 10.1519)) / rank(decay_linear(correlation(` | Alpha#072利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 207 | WorldQuant Alpha#073：VWAP变化衰减排名与开低加权收益变化衰减排名取最大 | A股 / 股票 | `(max(rank(decay_linear(delta(vwap, 4.72775), 2.91864)), Ts_Rank(decay_linear(((delta(((open * 0.147155) + (low` | Alpha#073利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 208 | WorldQuant Alpha#074：收盘与ADV30相关性排名和高价VWAP成交量相关性排名比较 | A股 / 股票 | `((rank(correlation(close, sum(adv30, 37.4843), 15.1365)) < rank(correlation(rank(((high * 0.0261661) + (vwap *` | Alpha#074利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 209 | WorldQuant Alpha#075：VWAP成交量相关性排名和低价ADV50相关性排名比较 | A股 / 股票 | `(rank(correlation(vwap, volume, 4.24304)) < rank(correlation(rank(low), rank(adv50), 12.4413)))` | Alpha#075利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 210 | WorldQuant Alpha#076：VWAP变化衰减排名与行业中性低价ADV81相关性时序排名取最大 | A股 / 股票 | `(max(rank(decay_linear(delta(vwap, 1.24383), 11.8259)), Ts_Rank(decay_linear(Ts_Rank(correlation(IndNeutralize` | Alpha#076利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 211 | WorldQuant Alpha#077：高低价与VWAP价差衰减排名和中点ADV40相关性排名取最小 | A股 / 股票 | `min(rank(decay_linear(((((high + low) / 2) + high) - (vwap + high)), 20.0451)), rank(decay_linear(correlation(` | Alpha#077利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 212 | WorldQuant Alpha#078：低价VWAP聚合与ADV40相关性排名的幂 | A股 / 股票 | `(rank(correlation(sum(((low * 0.352233) + (vwap * (1 - 0.352233))), 19.7428), sum(adv40, 19.7428), 6.83313))^r` | Alpha#078利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 213 | WorldQuant Alpha#079：行业中性加权收开价变化排名与VWAP和ADV150相关性比较 | A股 / 股票 | `(rank(delta(IndNeutralize(((close * 0.60733) + (open * (1 - 0.60733))), IndClass.sector), 1.23438)) < rank(cor` | Alpha#079利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 214 | WorldQuant Alpha#080：行业中性开高价变化符号排名与高价ADV10相关性时序排名幂 | A股 / 股票 | `((rank(Sign(delta(IndNeutralize(((open * 0.868128) + (high * (1 - 0.868128))), IndClass.industry), 4.04545)))^` | Alpha#080利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 215 | WorldQuant Alpha#081：VWAP与ADV10相关性排名乘积对数和VWAP成交量相关性排名比较 | A股 / 股票 | `((rank(Log(product(rank((rank(correlation(vwap, sum(adv10, 49.6054), 8.47743))^4)), 14.9655))) < rank(correlat` | Alpha#081利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 216 | WorldQuant Alpha#082：开盘变化衰减排名与行业中性成交量开盘相关性时序排名取最小 | A股 / 股票 | `(min(rank(decay_linear(delta(open, 1.46063), 14.8717)), Ts_Rank(decay_linear(correlation(IndNeutralize(volume,` | Alpha#082利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 217 | WorldQuant Alpha#083：延迟二日高低价幅度排名与成交量排名相对价差归一化 | A股 / 股票 | `((rank(delay(((high - low) / (sum(close, 5) / 5)), 2)) * rank(rank(volume))) / (((high - low) / (sum(close, 5)` | Alpha#083利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 218 | WorldQuant Alpha#084：VWAP距十五日高点的时序排名按收盘变化做有符号幂 | A股 / 股票 | `SignedPower(Ts_Rank((vwap - ts_max(vwap, 15.3217)), 20.7127), delta(close, 4.96796))` | Alpha#084利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 219 | WorldQuant Alpha#085：高收价与ADV30相关性排名和中点成交量相关性排名的幂 | A股 / 股票 | `(rank(correlation(((high * 0.876703) + (close * (1 - 0.876703))), adv30, 9.61331))^rank(correlation(Ts_Rank(((` | Alpha#085利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 220 | WorldQuant Alpha#086：收盘与ADV20相关性时序排名和收盘VWAP偏离排名比较 | A股 / 股票 | `((Ts_Rank(correlation(close, sum(adv20, 14.7444), 6.00049), 20.4195) < rank(((open + close) - (vwap + open))))` | Alpha#086利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 221 | WorldQuant Alpha#087：收盘VWAP加权变化衰减排名与行业中性ADV81收盘相关性绝对值排名取最大 | A股 / 股票 | `(max(rank(decay_linear(delta(((close * 0.369701) + (vwap * (1 - 0.369701))), 1.91233), 2.65461)), Ts_Rank(deca` | Alpha#087利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 222 | WorldQuant Alpha#088：开低排名减高收排名衰减与收盘ADV60相关性时序排名取最小 | A股 / 股票 | `min(rank(decay_linear(((rank(open) + rank(low)) - (rank(high) + rank(close))), 8.06882)), Ts_Rank(decay_linear` | Alpha#088利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 223 | WorldQuant Alpha#089：低价ADV10相关性衰减时序排名减行业中性VWAP变化排名 | A股 / 股票 | `(Ts_Rank(decay_linear(correlation(((low * 0.967285) + (low * (1 - 0.967285))), adv10, 6.94279), 5.51607), 3.79` | Alpha#089利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 224 | WorldQuant Alpha#090：收盘距短期高点排名与行业中性ADV40低价相关性时序排名幂 | A股 / 股票 | `((rank((close - ts_max(close, 4.66719)))^Ts_Rank(correlation(IndNeutralize(adv40, IndClass.subindustry), low, ` | Alpha#090利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 225 | WorldQuant Alpha#091：行业中性收盘成交量相关性双重衰减排名减VWAP ADV30相关性排名 | A股 / 股票 | `((Ts_Rank(decay_linear(decay_linear(correlation(IndNeutralize(close, IndClass.industry), volume, 9.74928), 16.` | Alpha#091利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 226 | WorldQuant Alpha#092：高低收与低开比较的衰减排名和低价ADV30相关性排名取最小 | A股 / 股票 | `min(Ts_Rank(decay_linear(((((high + low) / 2) + close) < (low + open)), 14.7221), 18.8683), Ts_Rank(decay_line` | Alpha#092利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 227 | WorldQuant Alpha#093：行业中性VWAP与ADV81相关性时序排名除以收盘VWAP加权变化排名 | A股 / 股票 | `(Ts_Rank(decay_linear(correlation(IndNeutralize(vwap, IndClass.industry), adv81, 17.4193), 19.848), 7.54455) /` | Alpha#093利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 228 | WorldQuant Alpha#094：VWAP距低点排名与VWAP ADV60相关性时序排名幂 | A股 / 股票 | `((rank((vwap - ts_min(vwap, 11.5783)))^Ts_Rank(correlation(Ts_Rank(vwap, 19.6462), Ts_Rank(adv60, 4.02992), 18` | Alpha#094利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 229 | WorldQuant Alpha#095：开盘距低点排名与中点ADV40相关性排名五次幂的时序排名比较 | A股 / 股票 | `(rank((open - ts_min(open, 12.4105))) < Ts_Rank((rank(correlation(sum(((high + low) / 2), 19.1351), sum(adv40,` | Alpha#095利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 230 | WorldQuant Alpha#096：VWAP成交量相关性衰减排名与相关性极值位置衰减排名取最大 | A股 / 股票 | `(max(Ts_Rank(decay_linear(correlation(rank(vwap), rank(volume), 3.83878), 4.16783), 8.38151), Ts_Rank(decay_li` | Alpha#096利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 231 | WorldQuant Alpha#097：行业中性低价VWAP变化排名减低价ADV60相关性嵌套排名 | A股 / 股票 | `((rank(decay_linear(delta(IndNeutralize(((low * 0.721001) + (vwap * (1 - 0.721001))), IndClass.industry), 3.37` | Alpha#097利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 232 | WorldQuant Alpha#098：VWAP与ADV5相关性衰减排名减开盘ADV15相关性极小值位置排名 | A股 / 股票 | `(rank(decay_linear(correlation(vwap, sum(adv5, 26.4719), 4.58418), 7.18088)) - rank(decay_linear(Ts_Rank(Ts_Ar` | Alpha#098利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 233 | WorldQuant Alpha#099：中点ADV60相关性排名和低价成交量相关性排名比较 | A股 / 股票 | `((rank(correlation(sum(((high + low) / 2), 19.8975), sum(adv60, 19.8975), 8.8136)) < rank(correlation(low, vol` | Alpha#099利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 234 | WorldQuant Alpha#100：行业中性价位区间成交量缩放与收盘ADV20相关性极小值的加权差 | A股 / 股票 | `(0 - (1 * (((1.5 * scale(indneutralize(indneutralize(rank(((((close - low) - (high - close)) / (high - low)) *` | Alpha#100利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 235 | WorldQuant Alpha#101：日内收盘开盘收益按日内高低价振幅标准化 | A股 / 股票 | `((close - open) / ((high - low) + .001))` | Alpha#101利用价格路径与成交量流动性之间的时序关系捕捉股票横截面预期收益差异，排名或中性化步骤旨在隔离规模与行业暴露。 |
| 236 | 三项式树隐含参数曲面因子 | 股指期货 / 期权 | `\hat{\theta}_t=\arg\min_{\theta}\sum_{j=1}^{J}(C^{tree}_j(\theta)-C^{mkt}_j)^2` | 复制组合把风险中性参数与真实世界漂移和方向概率联系起来，参数曲面变化携带期权风险信息。 |
| 237 | 中国国债主成分VaR因子 | 商品期货 / CTA / 债券 / 利率 | `VaR_t=z_{\alpha}\sqrt{\mathbf D_t^{\top}\Sigma_{f,t}\mathbf D_t}` | 用主成分久期向量和主成分协方差矩阵估计债券组合VaR，集中反映水平、斜率和曲率的联合风险。 |
| 238 | 中国国债主成分久期敏感度因子 | 商品期货 / CTA / 债券 / 利率 | `D^{PC}_{k,t}=-\frac{1}{P_t}\frac{\partial P_t}{\partial f_{k,t}}` | 以债券价格对第k个主成分状态的偏导除以价格，得到主成分久期，直接量化组合对曲线因子的敏感度。 |
| 239 | 中国国债主成分凸性因子 | 商品期货 / CTA / 债券 / 利率 | `C^{PC}_{k,t}=\frac{1}{P_t}\frac{\partial^2P_t}{\partial f_{k,t}^2}` | 计算债券价格对主成分状态的二阶偏导并归一化，刻画大幅曲线移动下的非线性利率风险。 |
| 240 | 中国国债收益率曲线曲率主成分因子 | 商品期货 / CTA / 债券 / 利率 | `PCA^{C}_t=\sum_{i=1}^{N}u_{3i}\,\Delta y_{i,t}` | 以第三主成分载荷投影收益率变化，提取中段相对两端的曲率变动，补充水平和斜率风险。 |
| 241 | 中国国债收益率曲线水平主成分因子 | 商品期货 / CTA / 债券 / 利率 | `PCA^{L}_t=\sum_{i=1}^{N}u_{1i}\,\Delta y_{i,t}` | 以收益率变化在第一主成分载荷上的投影提取曲线水平移动，捕捉中国国债全期限同步变动。 |
| 242 | 中国国债零息价格贴现因子 | 商品期货 / CTA / 债券 / 利率 | `P_t=F\,e^{-r_t\,\tau_t}` | 按论文的零息债定价式将面值以连续复利贴现，形成可复核的国债价格基准和利率敏感度输入。 |
| 243 | 中小买大卖因子 | A股 / 股票 | `\text{中小买大卖} = \frac{\text{中小订单成交量} - \text{中小订单成交量的滚动均值}}{\text{中小订单成交量的滚动标准差}}` | 中小订单承接大单卖出的行为反映了卖出供给是否得到充分消化，当中小订单能够有效承接大单卖出时，表明卖压衰竭，流动性修复。 |
| 244 | 中期限插值缺口因子 | 股指期货 / 期权 / 通用 / 跨资产 | `G=\sigma_{mid}-\mathrm{Interp}(\sigma_{ends})` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 245 | 中证1000指数期权动量择时因子 | A股 / 股票 / 股指期货 / 期权 | `\operatorname{sign}(R_{89,t}^{10d})\left\|R_{89,t}^{10d}\right\|^{0.5}` | 中证1000指数期权动量择时因子能够将来源文档中的十日收益、时点、方向函数信息转化为可回测信号。 |
| 246 | 中证1000期权隐含波动率择时因子 | A股 / 股票 / 股指期货 / 期权 | `IV_{85,t}^{30d}-RV_{85,t}^{30d}` | 中证1000期权隐含波动率择时因子能够将来源文档中的隐含波动率、实现波动率、时点信息转化为可回测信号。 |
| 247 | 主成分因子PC1 | 债券 / 利率 | `PC1 = \sum_{i=1}^{n} \lambda_i \cdot r_i` | PC1因子捕捉美债收益率曲线的整体水平变化，当收益率曲线水平上升时，预期标的在日度周期呈正向收益特征。 |
| 248 | 二十期情绪极端度因子 | 商品期货 / CTA | `\text{net\_z\_20} = \frac{\text{net\_sentiment} - \text{rolling\_mean(net\_sentiment, 20)}}{\text{rolling\_std` | 机构群体的情绪分布特征能够反映市场情绪的极端程度，当情绪极端度较高时，预期标的在日度周期呈正向收益特征。 |
| 249 | 五期情绪持续性因子 | 商品期货 / CTA | `\begin{cases} 1 & \text{若连续5期评级均为看多} \\ -1 & \text{若连续5期评级均为看空} \\ 0 & \text{否则} \end{cases}` | 该因子捕捉机构评级数据中的情绪持续性特征，预期在持续看多或持续看空的市场环境中，情绪持续性因子能够提供有效的预测信号。 |
| 250 | 交易所未平仓量集中度因子 | A股 / 股票 / 商品期货 / CTA | `P^{HHI}_t=\sum_{m=1}^{M}\left(\frac{OI_{m,t}}{\sum_jOI_{j,t}}\right)^2` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验交易所未平仓量集中度因子对后续收益、波动或流动性状态的解释能力。 |
| 251 | 仓单数据环比同比 | 商品期货 / CTA | `\text{环比同比} = \frac{\text{本期仓单数据} - \text{去年同期仓单数据}}{\text{去年同期仓单数据}}` | 当仓单数据环比同比变化显著时，预期标的在日度周期呈正向收益特征。 |
| 252 | 价格区间因子 | A股 / 股票 | `F = 0.25 \cdot VH80TAW + 0.25 \cdot MIH80TAW + 0.50 \cdot VPML10TAW` | 高价格区间成交量与成交量笔数因子与未来收益呈现显著的负相关性，而低价格区间每笔成交量因子与未来收益呈现显著的正相关性。 |
| 253 | 价格站上10日均线 | A股 / 股票 | `P_t > \frac{1}{10} \sum_{i=t-9}^{t} P_i` | 当价格站上10日均线时，表明中期趋势转多。该因子捕捉价格相对于10日均线的相对位置，以判断市场趋势。 |
| 254 | 价量背离因子 | A股 / 股票 | `Corr_{PV} = \text{Corr}(P_t, V_t) \\ Corr_{PM} = \text{Corr}(P_t, M_t) \\ Factor = \frac{1}{2} (Corr_{PV} + Co` | 当股票价格与成交量的相关性较低时，未来上涨的可能性较高。 |
| 255 | 信用债Carry利差因子 | 商品期货 / CTA / 债券 / 利率 | `CR^{carry}_t=\Delta t\,[c_t-y_t^{rf}-s_t^{cr}]` | 按收益率不变假设计算持有期Carry，将票息减去无风险融资和信用利差成本，识别静态持有回报。 |
| 256 | 信用债Par调整利差因子 | 商品期货 / CTA / 债券 / 利率 | `CR^{par}_t=s^{raw}_t-\phi\,(P_t-100)` | 对偏离面值的债券利差加入价格校正项，缓解高价债券机械性高利差的par/non-par偏差。 |
| 257 | 信用债危险率损失率交互因子 | 商品期货 / CTA / 债券 / 利率 | `CR^{haz}_t=1-e^{-h_t(1-L_t)\tau_t}` | 将危险率和损失给付率共同映射为期间违约损失概率，强调两参数的非线性交互而不是简单相加折现。 |
| 258 | 信用债相对价值利差因子 | 商品期货 / CTA / 债券 / 利率 | `CR^{RV}_t=s^{bond}_t-\widehat{s}^{curve}_t(T)` | 用债券观测利差减去同发行人参数曲线在该期限的拟合利差，提取信用债相对价值残差并等待回归。 |
| 259 | 信用利差曲线历史斜率因子 | 商品期货 / CTA / 债券 / 利率 | `CR^{slope}_t=\widehat{s}_t(T_{long})-\widehat{s}_t(T_{short})` | 比较参数化信用曲线长短期限利差，判断当前曲线相对历史的陡峭或平坦状态并构造期限交易信号。 |
| 260 | 信用曲线Rolldown收益因子 | 商品期货 / CTA / 债券 / 利率 | `CR^{roll}_t=P(y_{t+\Delta t},T-\Delta t)-P(y_{t,T})` | 在信用曲线保持不变的条件下让债券期限缩短，计算价格变化得到Rolldown收益，适合陡峭曲线环境。 |
| 261 | 信用曲线生存概率贴现因子 | 商品期货 / CTA / 债券 / 利率 | `V_t=\int_{0}^{T}c\,B(t,u)Q(u)\,du+F\,B(t,T)Q(T)+R_t` | 将票息和本金分别乘无风险贴现因子与生存概率，并加入回收价值，得到信用债理论价值以提取曲线偏离。 |
| 262 | 信用评级曲线单调性因子 | 商品期货 / CTA / 债券 / 利率 | `CR^{mono}_t=\sum_{r=1}^{R-1}\max\!\left(0,\widehat{s}_{r+1,t}-\widehat{s}_{r,t}\right)` | 惩罚拟合曲线中低评级利差低于高评级的违背单调性情形，保证评级风险溢价排序合理。 |
| 263 | 修复前套利违反计数因子 | 股指期货 / 期权 / 通用 / 跨资产 | `N_{arb,t}^{pre}=\sum_{j=1}^{J}\mathbf1\{A_{j,t}<0\}` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 264 | 修复后Delta离散因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\mathrm{SD}(\{\Delta^{(j)}\})` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 265 | 修复后VaR离散因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\mathrm{SD}(\{VaR^{(j)}\})` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 266 | 修复后Vega离散因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\mathrm{SD}(\{\nu^{(j)}\})` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 267 | 修复后对冲比率离散因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\mathrm{SD}(\{h^{(j)}\})` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 268 | 修复后隐含波动率离散因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\mathrm{SD}(\{\sigma^{(j)}\})` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 269 | 偏最小二乘择时得分 | 通用 / 跨资产 | `Score_t = \sum_{j=1}^{k}w_j z_{j,t}` | 通过偏最小二乘将多个择时信号聚合为单因子得分。 |
| 270 | 全球央行政策利率扩散指数 | 商品期货 / CTA / 债券 / 利率 | `\text{扩散指数} = \sum_{i=1}^{27} \text{净宽松度}_i \quad \text{其中} \quad \text{净宽松度}_i = \text{降息次数}_i - \text{加息次数}_` | 全球央行政策利率扩散指数能够有效预警流动性风险，提升资产组合的风险调整后收益。 |
| 271 | 净多空情绪因子 | 商品期货 / CTA | `bull_ratio - bear_ratio` | 当机构群体整体多空倾向偏向看多时，预期标的在日度周期呈正向收益特征。 |
| 272 | 前5%成交额集中度 | 通用 / 跨资产 | `Concentration_t=\frac{\sum_{i\in Top5\%}Amount_{i,t}}{\sum_i Amount_{i,t}}` | 全A股票中成交额排名前5%个股的成交额占比，用于监测微观交易结构集中。 |
| 273 | 加权移动平均因子（WMA） | 通用 / 跨资产 | `y_n=\sum_{j=0}^{p-1}w_jx_{n-p+1+j},\ \sum_jw_j=1` | 加权移动平均因子（WMA）通过公式刻画A bounded operator approach to technical indicators without lag中的可观测市场… |
| 274 | 动量/趋势因子 | 通用 / 跨资产 | `MOM_t = P_t / P_{t-k} - 1; Signal_t = sign(MOM_t)` | 动量/趋势因子通过公式刻画行业动量分域视角：再论行业轮动模型的因子化——申万金工因子观察第4期20260226中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 275 | 动量分布偏度 | 通用 / 跨资产 | `Skew_m = \frac{E[(m-\mu_m)^3]}{s_m^3}` | 股票截面动量分布的偏度，描述强动量尾部的非对称程度。 |
| 276 | 卖出反弹价格偏离因子 | A股 / 股票 | `LCP = \begin{cases}   \text{卖出订单成交后价格反弹偏离程度} & \text{当卖出订单成交后} \\   0 & \text{否则} \end{cases}` | 卖出反弹价格偏离因子捕捉了市场中的行为偏差或情绪变化，当卖出订单成交后，价格反弹偏离程度越大，未来上涨的概率越大。 |
| 277 | 卡尔曼创新冲击因子（Kalman Innovation） | A股 / 股票 / 商品期货 / CTA | `K^{innov}_t=y_t-H\hat x_{t\|t-1}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验卡尔曼创新冲击因子（Kalman Innovation）对后续收益、波动或流动… |
| 278 | 卡尔曼布林带标准化价差因子 | A股 / 股票 / 商品期货 / CTA | `K^{bb}_t=\frac{K^{pair}_t-\mu_{20,t}}{\sigma_{20,t}+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验卡尔曼布林带标准化价差因子对后续收益、波动或流动性状态的解释能力。 |
| 279 | 卡尔曼平滑收益因子 | A股 / 股票 / 商品期货 / CTA | `K^{smooth}_t=\frac{\hat x_t-\hat x_{t-1}}{\hat x_{t-1}+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验卡尔曼平滑收益因子对后续收益、波动或流动性状态的解释能力。 |
| 280 | 卡尔曼极值位置因子 | A股 / 股票 / 商品期货 / CTA | `K^{ext}_t=\frac{\hat x_t-\min_{n}\hat x}{\max_{n}\hat x-\min_{n}\hat x+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验卡尔曼极值位置因子对后续收益、波动或流动性状态的解释能力。 |
| 281 | 卡尔曼滤波斜率状态因子（Kalman Slope） | A股 / 股票 / 商品期货 / CTA | `K^{slope}_t=s_t-s_{t-1}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验卡尔曼滤波斜率状态因子（Kalman Slope）对后续收益、波动或流动性状态… |
| 282 | 卡尔曼滤波水平状态因子（Kalman Level） | A股 / 股票 / 商品期货 / CTA | `K^{level}_t=\ell_t-\ell_{t-1}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验卡尔曼滤波水平状态因子（Kalman Level）对后续收益、波动或流动性状态… |
| 283 | 历史波动率 HV | 通用 / 跨资产 | `HV=√(annual)·std(log(P_t/P_{t-1}))` | 由历史对数收益标准差年化得到实现波动率。 |
| 284 | 双均线交叉 | A股 / 股票 / ETF / 基金 | `\text{MACROSSt} = \text{TSMOMfast} - \text{TSMOMslow}` | 双均线交叉因子捕捉的是趋势的启动与加速阶段，当短期移动平均线从下穿过多长期移动平均线时，表明趋势可能开始反转或加速。 |
| 285 | 变点严重度因子 | 通用 / 跨资产 | `\nu_t=1-(1+e^{-(nlml_C-nlml_M)})^{-1}` | 变点严重度因子通过公式刻画Slow Momentum with Fast Reversion: A Trading Strategy Using Deep Learning an… |
| 286 | 变点位置因子 | 通用 / 跨资产 | `\gamma_t=(c-(t-l))/l` | 变点位置因子通过公式刻画Slow Momentum with Fast Reversion: A Trading Strategy Using Deep Learning and… |
| 287 | 可转债估值偏离因子 | 债券 / 利率 | `\frac{P_{29,t}^{cb}-P_{29,t}^{model}}{P_{29,t}^{model}}` | 可转债估值偏离因子能够将来源文档中的转债价格、模型价格、时点信息转化为可回测信号。 |
| 288 | 可转债双低排序因子 | 债券 / 利率 | `Rank_{81,t}^{dual}=Rank_{81,t}^{price}+Rank_{81,t}^{premium}` | 可转债双低排序因子能够将来源文档中的价格排名、溢价排名、时点信息转化为可回测信号。 |
| 289 | 可转债择时低仓位信号因子 | 债券 / 利率 | `\frac{1}{1+\exp\left[-(z_{30,t}^{trend}-z_{30,t}^{risk})\right]}` | 可转债择时低仓位信号因子能够将来源文档中的趋势分数、风险分数、时点信息转化为可回测信号。 |
| 290 | 商品期货基差动量因子 | 商品期货 / CTA / 股指期货 / 期权 | `\left(\frac{F_{72,t}-S_{72,t}}{S_{72,t}}\right)-\left(\frac{F_{72,t-5}-S_{72,t-5}}{S_{72,t-5}}\right)` | 商品期货基差动量因子能够将来源文档中的期货价格、现货价格、五日前期货信息转化为可回测信号。 |
| 291 | 商品期货展期收益因子 | 商品期货 / CTA | `\frac{F_{69,t}^{near}-F_{69,t}^{far}}{S_{69,t}}` | 商品期货展期收益因子能够将来源文档中的近月期货、远月期货、现货价格信息转化为可回测信号。 |
| 292 | 商品期货换月跳空修正因子（Roll-Jump Rule） | 商品期货 / CTA | `\Delta \text{price}(\hat{y}_{t,q}) = -E[\hat{y}_{t,q}^2] + 2E[\hat{y}_{t,q}R_{t,q}] - E[R_{t,q}^2] \quad \text` | 通过调整期货合约的滚动跳跃规则，可以减少预测误差，提高预测精度。 |
| 293 | 商品期货期限结构斜率因子 | 商品期货 / CTA | `\frac{\ln F_{70,t}^{far}-\ln F_{70,t}^{near}}{T_{70}^{far}-T_{70}^{near}}` | 商品期货期限结构斜率因子能够将来源文档中的远月价格、近月价格、远月到期信息转化为可回测信号。 |
| 294 | 回购利率变动因子 | 债券 / 利率 | `\Delta Repo_{63,t}^{7d}=Repo_{63,t}^{7d}-Repo_{63,t-1}^{7d}` | 回购利率变动因子能够将来源文档中的七日回购利率、前日回购利率、差分算子信息转化为可回测信号。 |
| 295 | 因子下期收益择时信号 | 通用 / 跨资产 | `T_t = Corr_t` | 用择时信号与因子下期多头收益的滚动相关衡量择时方向。 |
| 296 | 国债收益率曲线斜率因子 | 商品期货 / CTA / 债券 / 利率 | `Y_{62,t}^{30y}-Y_{62,t}^{1y}` | 国债收益率曲线斜率因子能够将来源文档中的30年收益率、1年收益率、时点信息转化为可回测信号。 |
| 297 | 国债期货CTD净基差因子 | 股指期货 / 期权 / 债券 / 利率 | `NB_t=P^{bond}_t-(F^{fut}_t\,CF_t+AI_t)` | 计算债券现货价格与期货价格乘转换因子加应计利息之差，最低净基差债券定义为最便宜可交割券。 |
| 298 | 国债期货交割选择权价值因子 | 债券 / 利率 | `OP^{del}_t=\max_{j\in\mathcal D}\{-NB_{j,t}\}-\min_{j\in\mathcal D}\{-NB_{j,t}\}` | 比较可交割券净基差的最优与次优差异，近似衡量空头交割选择权价值和CTD切换风险。 |
| 299 | 国债期货基差年化收益因子 | 股指期货 / 期权 / 债券 / 利率 | `BA_t=\frac{P^{bond}_t-F^{fut}_tCF_t}{F^{fut}_tCF_t}\frac{365}{d_t}` | 将现货与转换后期货价格差除以期货价值并年化，衡量持有至交割的基差收益机会。 |
| 300 | 国债期货转换因子偏差因子 | 债券 / 利率 | `CF_t=\frac{P_{6\%,t}}{100}` | 用6%标准收益率下可交割债券价格除以100得到转换因子，比较实际收益率曲线下的交割定价偏差。 |
| 301 | 备兑ETF波动率收益因子 | ETF / 基金 / 通用 / 跨资产 | `Premium_{48,t}\cdot\sigma_{48,t}^{impl}-c_{48}Turn_{48,t}` | 备兑ETF波动率收益因子能够将来源文档中的权利金、隐含波动率、换手率信息转化为可回测信号。 |
| 302 | 备兑策略下行缓冲率因子 | 通用 / 跨资产 | `\frac{Premium_{47,t}}{\|R_{47,t}^{under}\|+\epsilon_{47}}` | 备兑策略下行缓冲率因子能够将来源文档中的期权金、标的跌幅、平滑项信息转化为可回测信号。 |
| 303 | 备兑认购上行牺牲因子 | 通用 / 跨资产 | `\frac{\max(S_{46,t}-K_{46,t},0)}{S_{46,t}}` | 备兑认购上行牺牲因子能够将来源文档中的标的价格、执行价、时点信息转化为可回测信号。 |
| 304 | 备兑认购权利金收益因子 | 通用 / 跨资产 | `\frac{Premium_{45,t}}{S_{45,t}}-\frac{\max(S_{45,t}-K_{45,t},0)}{S_{45,t}}` | 备兑认购权利金收益因子能够将来源文档中的权利金、标的价格、执行价信息转化为可回测信号。 |
| 305 | 多空组合权重 | 通用 / 跨资产 | `w_i∝score_i/σ_i` | 因子分数与波动率共同决定头寸，控制单品种风险。 |
| 306 | 大买大卖因子 | A股 / 股票 | `\text{大买大卖} = \frac{\text{每日大买订单成交量}}{\text{滚动均值} + \text{滚动标准差}}` | 大买大卖因子捕捉卖压释放后的流动性修复机会，当长期卖盘逐渐缩量时，短期内仍有部分交易者因资金需求或风险约束而卖出，随着这部分筹码被承接，市场进入阶段性的“卖无可卖”状态，边际卖压… |
| 307 | 大单净买入因子 | A股 / 股票 | `\text{大单净买入} = \sum_{i=1}^{N} \mathbb{I}(\text{订单成交量} > \mu + k\sigma) \cdot (\text{买入量} - \text{卖出量})` | 大单集中净买入在短期内形成价格冲击，部分需求提前兑现，随着买盘减弱，价格容易出现一定回吐，因此与后续短期收益呈弱负相关；在更长时间维度上，持续净买入则可能反映资金配置方向及基本面… |
| 308 | 宏观动量因子 | A股 / 股票 | `\text{宏观动量} = \begin{cases} \text{底部反弹日动量} & \text{当市场出现底部反弹时} \\ \text{顶部切换日动量} & \text{当市场出现顶部切换时} \\ \text{` | 宏观经济数据公布日的市场信号能够有效指导未来一段时间的投资，通过时点动量的概念，捕捉市场转折点和事件冲击日的信号，可以提高投资收益。 |
| 309 | 实现方差虚值速率函数因子 | 股指期货 / 期权 / 通用 / 跨资产 | `I_{OTM}(x)=\inf_{\phi}\mathcal{I}(\phi)` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 310 | 对数收益因子 | 通用 / 跨资产 | `r_t=\log(P_t)-\log(P_{t-1})` | 对数收益因子通过公式刻画The Quarter-Hour Effect: Periodic Algorithmic Trading and Return Predictabili… |
| 311 | 市场流动性压力信号 | 商品期货 / CTA / 债券 / 利率 | `当综合压力得分超过滚动阈值上限的天数达到一定阈值时，判定市场流动性趋紧。具体计算方式如下： \begin{cases} -1 & \text{当综合压力得分超过滚动阈值上限的天数大于等于2天} \\ 1 & \text{` | 当市场流动性趋紧时，多资产的分散化效果会阶段性失灵，导致资产组合面临较大的回撤风险。通过监测多资产隐含波动率的异常跳升情况，可以提前预警流动性风险，规避资产普跌时期。 |
| 312 | 带符号订单流因子 | 通用 / 跨资产 | `OF_t=\sum_{k\in t}V_kD_k` | 带符号订单流因子通过公式刻画The Quarter-Hour Effect: Periodic Algorithmic Trading and Return Predictabi… |
| 313 | 平值方差展开系数因子 | 股指期货 / 期权 / 通用 / 跨资产 | `c_{ATM}=\partial^2 C_{var}/\partial k^2\|_{0}` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 314 | 平值隐含偏度因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\partial\sigma_{imp}/\partial k\|_{k=0}` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 315 | 平均融资持有天数 | A股 / 股票 | `AFHDt = Avg(融资偿还额,60)` | 当融资持有天数较长时，表明资金持有股票的时间较长，可能预示着股价的长期趋势。 |
| 316 | 强顶分型 | A股 / 股票 | `K3 < rac{K1 + K2}{2}` | 当第三根K线的收盘价低于第一根K线的中间部位时，表明空方力量非常坚决，下跌动能强。 |
| 317 | 微价差偏移 | A股 / 股票 / 海外股票 / 期货 | `\text{微价差偏移} = \frac{\mu - m}{m}` | 微价差偏移因子通过评估限价订单填单时机的毒性成本，捕捉最佳填单时机，提高交易质量。 |
| 318 | 微笑曲率因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\partial^2\sigma_{imp}/\partial k^2\|_{k=0}` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 319 | 微观结构价差 | 通用 / 跨资产 | `spread=(ask-bid)/mid` | 买卖价差相对中间价衡量交易成本与流动性。 |
| 320 | 持仓量分析 | 商品期货 / CTA / 债券 / 利率 | `\text{持仓量变化} = \begin{cases} \text{增加} & \text{短期平均持仓量} > \text{长期平均持仓量} \\ \text{减少} & \text{短期平均持仓量} < \text` | 持仓量分析因子捕捉了市场参与者在不同时间窗口内的持仓变化，通过比较短期与长期持仓量的变化，可以预测市场的趋势变化。 |
| 321 | 持续上升趋势 | A股 / 股票 | `SustainedUptrend = \begin{cases} 1 & \text{if price path shows sustained uptrend} \\ 0 & \text{otherwise} \end` | 持续上升趋势的几何特征能够预测未来收益，通过识别这些特征，可以捕捉到市场的上升趋势。 |
| 322 | 指数加权移动平均 | A股 / 股票 | `c_s = \alpha^s` | 当市场处于趋势主导状态时，指数加权移动平均能够有效捕捉短期趋势，而在随机游走或短期反转主导的市场状态下，该因子的表现较弱。 |
| 323 | 方差期权隐含波动率因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\sigma_{var}(K,T)=\sqrt{\frac{K}{T}}` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 324 | 无滞后加权移动平均因子 | 通用 / 跨资产 | `P(M_w)=2M_w-M_w^2` | 无滞后加权移动平均因子通过公式刻画A bounded operator approach to technical indicators without lag中的可观测市场现象… |
| 325 | 无风险利率微笑二次系数因子 | 股指期货 / 期权 / 债券 / 利率 | `\sigma^2(m)=a_0+a_1m+a_2m^2` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 326 | 日内 VWAP | 通用 / 跨资产 | `VWAP_t=Σ(P_iV_i)/ΣV_i` | 成交量加权平均价作为日内公允价格基准。 |
| 327 | 日度动量收益因子 | 通用 / 跨资产 | `\hat r_{t-1,t}=r_{t-1,t}/\sigma_t` | 日度动量收益因子通过公式刻画Trading with the Momentum Transformer: An Intelligent and Interpretable Arc… |
| 328 | 月内季节性收益因子（Day-of-Month） | 商品期货 / CTA | `\text{sk}(t) = \sum_{j=1}^{T} \frac{\kappa_b(x_k(j) - x_k(t))}{\sum_{i=1}^{T} \kappa_b(x_k(i) - x_k(t))} \cdot` | 月末前的几天通常显示正收益，而月初则显示负收益，这种效应可能与机构驱动的政策再平衡和可预测的月末现金流量有关。 |
| 329 | 期债持仓变化压力因子 | 债券 / 利率 | `\frac{\Delta OI_{26,t}}{OI_{26,t-1}+\epsilon_{26}}\operatorname{sign}(R_{26,t})` | 期债持仓变化压力因子能够将来源文档中的持仓变化、前日持仓、期债收益信息转化为可回测信号。 |
| 330 | 期债量价共振因子 | 债券 / 利率 | `\operatorname{sign}(R_{27,t}^{5d})\operatorname{sign}(\Delta V_{27,t}^{5d})\left\|R_{27,t}^{5d}\right\|` | 期债量价共振因子能够将来源文档中的五日收益、成交量变化、成交量信息转化为可回测信号。 |
| 331 | 期权IV分位反转因子 | 股指期货 / 期权 / 通用 / 跨资产 | `Q_{87,0.8}(IV)-IV_{87,t}` | 期权IV分位反转因子能够将来源文档中的高分位IV、当前IV、时点信息转化为可回测信号。 |
| 332 | 期权偏度因子 | A股 / 股票 / 股指期货 / 期权 | `\text{期权偏度} = \text{上证50ETF110比90偏度}` | 期权偏度因子通过衡量期权市场的偏度来捕捉短期反转机会，特别是在超跌后的反弹场景下表现较好。 |
| 333 | 期权偏度风险溢价因子 | 股指期货 / 期权 / 通用 / 跨资产 | `IV^{put}_{50,t}-IV^{call}_{50,t}-\lambda_{50}R_{50,t}^{skew}` | 期权偏度风险溢价因子能够将来源文档中的认沽IV、认购IV、偏度收益信息转化为可回测信号。 |
| 334 | 期权到期日拥挤度因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\frac{\sum_{k\in\mathcal T_{92}}OI_{92,k,t}}{\sum_{k}OI_{92,k,t}+\epsilon_{92}}` | 期权到期日拥挤度因子能够将来源文档中的合约持仓、临近到期集合、平滑项信息转化为可回测信号。 |
| 335 | 期权成交量未平仓量比因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\frac{Vol_{91,t}^{opt}}{OI_{91,t}^{opt}+\epsilon_{91}}` | 期权成交量未平仓量比因子能够将来源文档中的期权成交量、未平仓量、平滑项信息转化为可回测信号。 |
| 336 | 期权持仓沽购比 | A股 / 股票 / 股指期货 / 期权 | `\text{期权持仓沽购比} = \frac{\text{期权持仓量中的购比}}{\text{期权持仓量中的沽比}}` | 期权持仓沽购比通过比较期权持仓量中的购沽比来衡量长期趋势，当购沽比高时，表明市场预期看涨，反之则看跌。 |
| 337 | 期权时间价值衰减因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\frac{\Theta_{52,t+1}-\Theta_{52,t}}{\Delta t_{52}}` | 期权时间价值衰减因子能够将来源文档中的Theta、下一期Theta、时间间隔信息转化为可回测信号。 |
| 338 | 期权杠杆效率因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\frac{\|\Delta_{51,t}\|S_{51,t}}{Premium_{51,t}+\epsilon_{51}}` | 期权杠杆效率因子能够将来源文档中的Delta、标的价格、权利金信息转化为可回测信号。 |
| 339 | 期权波动率曲面热力图梯度因子 | A股 / 股票 / 股指期货 / 期权 | `G_t=\sqrt{(\partial_k\sigma_{imp,t})^2+(\partial_T\sigma_{imp,t})^2}` | 曲面局部梯度反映市场对不同执行价和期限未来波动的非均衡预期。 |
| 340 | 期权组合凸性暴露因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\Gamma_{44,t}S_{44,t}^{2}+\mathrm{Vega}_{44,t}\sigma_{44,t}` | 期权组合凸性暴露因子能够将来源文档中的Gamma、标的价格、Vega、隐含波动率信息转化为可回测信号。 |
| 341 | 期权跨式隐含波动率因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\frac{IV^{call}_{49,t}+IV^{put}_{49,t}}{2}-IV^{atm}_{49,t}` | 期权跨式隐含波动率因子能够将来源文档中的认购IV、认沽IV、平值IV信息转化为可回测信号。 |
| 342 | 期权隐含偏度择时因子 | 股指期货 / 期权 / 通用 / 跨资产 | `Skew_{90,t}^{25d}-\operatorname{median}_{60}(Skew_{90})` | 期权隐含偏度择时因子能够将来源文档中的25日偏度、滚动中位数、时点信息转化为可回测信号。 |
| 343 | 期权隐波期限溢价因子 | 股指期货 / 期权 / 通用 / 跨资产 | `IV_{86,t}^{90d}-IV_{86,t}^{30d}` | 期权隐波期限溢价因子能够将来源文档中的长端IV、短端IV、时点信息转化为可回测信号。 |
| 344 | 期货MACD柱线斜率因子 | 商品期货 / CTA | `\left[(EMA_{38,t}^{12}-EMA_{38,t}^{26})-DEA_{38,t}\right]-\left[(EMA_{38,t-1}^{12}-EMA_{38,t-1}^{26})-DEA_{38,` | 期货MACD柱线斜率因子能够将来源文档中的快线、慢线、信号线信息转化为可回测信号。 |
| 345 | 期货会员持仓 | A股 / 股票 / 商品期货 / CTA | `\text{持仓变化} = \frac{\text{当前持仓} - \text{前一日持仓}}{\text{前一日持仓}}` | 期货会员持仓因子通过捕捉机构投资者的持仓变化，反映其交易行为偏差，预期在趋势跟踪和拐点识别上表现优异。 |
| 346 | 期货均线乖离率因子 | 商品期货 / CTA | `\frac{P_{37,t}-MA_{37,t}^{20}}{MA_{37,t}^{20}+\epsilon_{37}}` | 期货均线乖离率因子能够将来源文档中的期货价格、20日均线、平滑项信息转化为可回测信号。 |
| 347 | 期货多因子标准化 | 商品期货 / CTA | `z_i=(x_i-median_i)/MAD_i` | 对各因子做稳健截面标准化，降低极端值影响后合成。 |
| 348 | 期货支撑阻力突破因子 | 商品期货 / CTA | `\mathbf{1}\{P_{39,t}>R_{39,t}^{20}\}-\mathbf{1}\{P_{39,t}<S_{39,t}^{20}\}` | 期货支撑阻力突破因子能够将来源文档中的价格、阻力位、支撑位信息转化为可回测信号。 |
| 349 | 期货趋势波动调整因子 | 商品期货 / CTA | `\frac{EMA_{40,t}^{10}-EMA_{40,t}^{30}}{ATR_{40,t}^{14}+\epsilon_{40}}` | 期货趋势波动调整因子能够将来源文档中的短均线、长均线、平均真实波幅信息转化为可回测信号。 |
| 350 | 机构持仓占比变化 | A股 / 股票 | `F_t = \frac{P_t - P_{t-1}}{P_{t-1}} \times 100\%` | 机构持仓占比变化因子捕捉机构资金的流入流出情况，当机构资金流入某股票时，该股票未来收益有望提高。 |
| 351 | 标准化斜率因子 | 通用 / 跨资产 | `z_t=(\Delta\tilde y_t-\mu_{train})/\sigma_{train}` | 标准化斜率因子通过公式刻画Forecast-to-Fill: Benchmark-Neutral Alpha and Billion-Dollar Capacity in Gol… |
| 352 | 波动率×动量二维分域 | 通用 / 跨资产 | `G_{ij}=\mathbf{1}(\sigma\in i,m\in j)` | 将股票按波动率与动量二者交叉分组形成二维分域标签。 |
| 353 | 波动率分位回归因子 | 通用 / 跨资产 | `\frac{\sigma_{68,t}-Q_{68,0.5}}{Q_{68,0.9}-Q_{68,0.1}+\epsilon_{68}}` | 波动率分位回归因子能够将来源文档中的当前波动率、中位数、高分位信息转化为可回测信号。 |
| 354 | 波动率分布偏度 | 通用 / 跨资产 | `Skew_\sigma = \frac{E[(\sigma-\mu_\sigma)^3]}{s_\sigma^3}` | 股票截面波动率分布的三阶标准化矩，衡量高波尾部不对称性。 |
| 355 | 波动率尾部失衡因子 | 通用 / 跨资产 | `\frac{Q_{66,0.95}(R)-Q_{66,0.05}(R)}{Q_{66,0.75}(R)-Q_{66,0.25}(R)+\epsilon_{66}}` | 波动率尾部失衡因子能够将来源文档中的上尾分位、下尾分位、上四分位信息转化为可回测信号。 |
| 356 | 波动率缩放收益输入因子 | 通用 / 跨资产 | `\hat r_{t-t\prime,t}=r_{t-t\prime,t}/\sigma_{t\prime}` | 波动率缩放收益输入因子通过波动率标准化收益，刻画风险调整后的动量强度，并检验其对未来收益的解释能力。 |
| 357 | 注意力核因子 | 通用 / 跨资产 | `k(x_{q,x,k})=\exp(\langle W_qx_{q,W,k}x_k\rangle/\sqrt{d_{att}})` | 注意力核因子通过公式刻画Trading with the Momentum Transformer: An Intelligent and Interpretable Archi… |
| 358 | 滚动资金流实时标准化因子 | 通用 / 跨资产 | `\frac{X_{6,t}-\operatorname{mean}_{20}(X_{6})}{\operatorname{std}_{20}(X_{6})+\epsilon_{6}}` | 滚动资金流实时标准化因子能够将来源文档中的资金流序列、滚动均值、滚动标准差信息转化为可回测信号。 |
| 359 | 滚动赫斯特趋势因子（Hurst） | A股 / 股票 / 商品期货 / CTA | `H_t=\frac{\log(R_t/S_t)}{\log n}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验滚动赫斯特趋势因子（Hurst）对后续收益、波动或流动性状态的解释能力。 |
| 360 | 独立于期限结构的流动性因子 | 商品期货 / CTA | `\frac{EMA15(CVS_t)}{Std60(CVS_t)} \cdot \frac{1}{1 + \max\left(\frac{Mean10(Amihud_t)}{Mean60(Amihud_t)}, 0\ri` | 当近三周收盘价持续偏离结算价且近期价格冲击相对偏低、成交额波动平稳时，标的资产的未来收益将呈现正向特征。 |
| 361 | 相对正跳跃方差因子（RRJVP） | A股 / 股票 / 商品期货 / CTA | `J^{RRJVP}_{i,t}=\frac{\sum_k(\max(\Delta p^{jump}_{i,t,k},0))^2}{RV_{i,t}+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验相对正跳跃方差因子（RRJVP）对后续收益、波动或流动性状态的解释能力。 |
| 362 | 相对跳跃方差因子（RRJV） | A股 / 股票 / 商品期货 / CTA | `J^{RRJV}_{i,t}=\frac{\sum_k(\Delta p^{jump}_{i,t,k})^2}{\sum_k(\Delta p_{i,t,k})^2+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验相对跳跃方差因子（RRJV）对后续收益、波动或流动性状态的解释能力。 |
| 363 | 看涨组合因子 | 通用 / 跨资产 | `p_{bull}=0.6p_{trend}+0.4m_t` | 看涨组合因子通过公式刻画Forecast-to-Fill: Benchmark-Neutral Alpha and Billion-Dollar Capacity in Gold… |
| 364 | 短中期动量综合信号 | 通用 / 跨资产 | `M_t = w_s Mom_{s,t}+w_l Mom_{l,t}` | 按权重合成短期与中期动量形成技术择时分数。 |
| 365 | 神经增强卡尔曼价差因子 | A股 / 股票 / 商品期货 / CTA | `K^{pair}_t=\hat\beta_t X_t-Y_t` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验神经增强卡尔曼价差因子对后续收益、波动或流动性状态的解释能力。 |
| 366 | 稳健期权价格上界因子 | 股指期货 / 期权 / 通用 / 跨资产 | `U(C)=\sup_{P\in\mathcal{M}}E_P[C]` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 367 | 稳健期权价格下界因子 | 股指期货 / 期权 / 通用 / 跨资产 | `L(C)=\inf_{P\in\mathcal{M}}E_P[C]` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 368 | 筹码分布因子 | 通用 / 跨资产 | `ChipConcentration = 1 - (Q90 - Q10) / MedianPrice` | 筹码分布因子通过公式刻画长江金工丨神经网络因子挖掘（六）：筹码分布因子中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 369 | 筹码差连续性 | A股 / 股票 | `当机构筹码成本高于散户且连续扩大时，表明机构在更高价格区间完成建仓，预示市场可能上涨；反之则可能下跌。具体计算公式如下： \begin{cases} \text{连续2/3/4周多头筹码差为正} & \text{机构筹码` | 当机构筹码成本高于散户且连续扩大时，表明机构在更高价格区间完成建仓，预示市场可能上涨；反之则可能下跌。 |
| 370 | 筹码成本分位 | 通用 / 跨资产 | `Cost_q=quantile(chip_{cost,q})` | 给定q分位对应的持仓成本价格，用于识别套牢区。 |
| 371 | 筹码留存比例 | A股 / 股票 | `survival_ratio = 1 - \frac{turnover}{100}` | 筹码留存比例较高的股票，表明其旧筹码继续留存程度高，可能反映了市场对该股票的长期看好态度，预期其未来价格表现较好。 |
| 372 | 筹码获利比例 | 通用 / 跨资产 | `Winner_t = \frac{\sum_{c\le P_t} Chips_t(c)}{\sum_c Chips_t(c)}` | 筹码获利比例通过公式刻画量化交易中，筹码分布指标如何计算【邢不行】中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 373 | 筹码集中度 | 通用 / 跨资产 | `Con_t=\frac{Q_{90,t}-Q_{10,t}}{Q_{50,t}}` | 以筹码成本分位跨度相对中位数衡量持仓成本集中程度。 |
| 374 | 粗糙波动率Hurst指数因子 | 股指期货 / 期权 / 通用 / 跨资产 | `H_t\in\left(0,\tfrac{1}{2}\right)` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 375 | 组合波动率偏度因子 | 通用 / 跨资产 | `\frac{E[(R_{65,t}-\bar R_{65})^{3}]}{\left(E[(R_{65,t}-\bar R_{65})^{2}]\right)^{3/2}+\epsilon_{65}}` | 组合波动率偏度因子能够将来源文档中的组合收益、均值收益、平滑项信息转化为可回测信号。 |
| 376 | 组合波动率加权暴露因子 | 通用 / 跨资产 | `\sum_{i=1}^{N_{67}}w_{67,i}\sigma_{67,i}-\sigma_{67}^{portfolio}` | 组合波动率加权暴露因子能够将来源文档中的资产权重、资产波动率、组合波动率信息转化为可回测信号。 |
| 377 | 网格候选池更新稳定因子 | 通用 / 跨资产 | `1-\frac{\|U_{56,t}^{1d}-U_{56,t}^{60d}\|}{\|U_{56,t}^{60d}\|+\epsilon_{56}}` | 网格候选池更新稳定因子能够将来源文档中的短窗候选池、长窗候选池、平滑项信息转化为可回测信号。 |
| 378 | 网格策略回撤恢复因子 | 通用 / 跨资产 | `\frac{NAV_{96,t}-NAV_{96}^{trough}}{NAV_{96}^{peak}-NAV_{96}^{trough}+\epsilon_{96}}` | 网格策略回撤恢复因子能够将来源文档中的当前净值、谷值净值、峰值净值信息转化为可回测信号。 |
| 379 | 美债收益率曲线斜率因子PC2 | 债券 / 利率 | `PC2 = \sum_{i=1}^{n} \lambda_i \cdot r_i` | PC2因子捕捉美债收益率曲线的斜率变化，当收益率曲线斜率上升时，预期标的在日度周期呈正向收益特征。 |
| 380 | 股指择时波动率阈值因子 | 商品期货 / CTA | `\mathbf{1}\{\sigma_{21,t}^{20d}<q_{21,0.6}\}\operatorname{sign}(R_{21,t}^{5d})` | 股指择时波动率阈值因子能够将来源文档中的20日波动率、分位阈值、五日收益信息转化为可回测信号。 |
| 381 | 股指择时趋势一致性因子 | 商品期货 / CTA | `\frac{1}{3}\sum_{h\in\{5,20,60\}}\operatorname{sign}(R_{23,t}^{h})` | 股指择时趋势一致性因子能够将来源文档中的多周期收益、周期集合、方向函数信息转化为可回测信号。 |
| 382 | 股指期货基差收益因子 | 股指期货 / 期权 | `\frac{F_{22,t}-S_{22,t}}{S_{22,t}}-\frac{F_{22,t-5}-S_{22,t-5}}{S_{22,t-5}}` | 股指期货基差收益因子能够将来源文档中的期货价格、现货指数、五日前期货信息转化为可回测信号。 |
| 383 | 股指策略换手惩罚因子 | 商品期货 / CTA | `R_{24,t}^{signal}-c_{24}Turn_{24,t}-f_{24}Lev_{24,t}` | 股指策略换手惩罚因子能够将来源文档中的信号收益、换手率、杠杆倍数信息转化为可回测信号。 |
| 384 | 股汇对冲指数 | A股 / 股票 | `\text{股汇对冲指数} = \text{汇率变动} - \text{股市变动}` | 当汇率下跌而股市上涨时，表明市场可能存在资金流入股市的迹象，反之则可能表明资金流出股市。 |
| 385 | 融资买入额 | A股 / 股票 | `\text{融资买入额} = \frac{\text{当日融资买入额}}{\text{当日总交易额}}` | 当市场情绪高涨，融资买入额增加时，预期标的在日度周期呈正向收益特征。 |
| 386 | 融资比率变动 | A股 / 股票 | `FBCR_t = MR_t - MR_{t-20}` | 当市场情绪过于高涨、融资盘在短期内快速累积时，股价往往在随后阶段出现回调或回归的可能性更大。 |
| 387 | 行业低位反弹空间因子 | A股 / 股票 | `\frac{C_t-\min_{j<w}C_{t-j}}{\max_{j<w}C_{t-j}-\min_{j<w}C_{t-j}+\varepsilon}` | 行业低位反弹空间因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 388 | 行业短线技术强度因子 | A股 / 股票 | `\frac{X_t-\operatorname{mean}_w(X_t)}{\operatorname{std}_w(X_t)+\varepsilon}` | 行业短线技术强度因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 389 | 行业趋势确认因子 | A股 / 股票 | `\frac{C_t-\max_{j=1}^{w}C_{t-j}}{\operatorname{ATR}_w+\varepsilon}` | 行业趋势确认因子的极端读数反映短周期订单、成交或价格状态变化，随后收益存在可重复的方向性差异。 |
| 390 | 观点熵因子 | 商品期货 / CTA | `-\sum_{i} p_i \cdot \log p_i / \log(3)` | 当评级分布均匀时，表明机构群体对某一品种的看法分歧较大，此时该品种的未来价格走势不确定性较高。 |
| 391 | 订单流响应报价 | A股 / 股票 | `\text{报价} = \text{订单流} + \text{信息泄漏} - \text{逆向选择成本}` | 订单流对报价的响应机制揭示了市场中的信息泄漏和逆向选择成本，当市场报价反映订单流时，市场中的信息泄漏会增加逆向选择成本。 |
| 392 | 订单类型转换概率 | A股 / 股票 | `G = 2 \sum_{i,j} (O_{ij} \log \frac{O_{ij}}{E_{ij}}) \quad \text{where} \quad E_{ij} = \frac{\sum_{i=1}^n O_{i` | 高市值股票的订单类型转换概率较高，表明在高市值股票中，连续提交相同订单的情况更为普遍。 |
| 393 | 负跳跃响应不对称因子 | 股指期货 / 期权 / 通用 / 跨资产 | `J_{asym,t}=J_{neg,t}-J_{pos,t}` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 394 | 资金流入持续性 | 通用 / 跨资产 | `persist=mean(sign(NF_{t-k:t}))` | 统计连续多日资金方向，过滤单日噪声并识别持续买入。 |
| 395 | 资金面利率预测偏离因子 | 债券 / 利率 | `Y_{61,t}^{3m}-\widehat{Y}_{61,t}^{3m}(X_{61,t})` | 资金面利率预测偏离因子能够将来源文档中的三月利率、预测利率、资金面变量信息转化为可回测信号。 |
| 396 | 赫尔移动平均线（HMA） | 债券 / 利率 | `\sum_{i=1}^{n} w_i x_i  \sum_{i=1}^{n} w_i` | 当利率趋势发生时，预期赫尔移动平均线（HMA）在每日信号中呈正向收益特征。 |
| 397 | 赫斯特动量阈值因子 | A股 / 股票 / 商品期货 / CTA | `H^{mom}_t=\mathbf{1}\{H_t>x\}(H_t-x)` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验赫斯特动量阈值因子对后续收益、波动或流动性状态的解释能力。 |
| 398 | 赫斯特均值回复因子 | A股 / 股票 / 商品期货 / CTA | `H^{mr}_t=\mathbf{1}\{H_t<0.5\}(0.5-H_t)` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验赫斯特均值回复因子对后续收益、波动或流动性状态的解释能力。 |
| 399 | 趋势星级 | 商品期货 / CTA / 债券 / 利率 | `\text{趋势星级} = \begin{cases} -5 & \text{看跌趋势强烈} \\ -4 & \text{看跌趋势较强} \\ -3 & \text{看跌趋势中等} \\ -2 & \text{看跌趋势较` | 趋势星级通过结合多个技术指标和持仓量、成交量的变化情况，能够捕捉到市场的趋势变化，预期在看涨趋势下，标的资产价格将上涨；在看跌趋势下，标的资产价格将下跌。 |
| 400 | 趋势突破距离 | 通用 / 跨资产 | `Break_t=\frac{P_t-\max_{u=t-n}^{t-1}P_u}{P_t}` | 当前价格相对过去n期高点的突破距离。 |
| 401 | 趋势置信度因子 | 通用 / 跨资产 | `p_{trend}=(\min(\max(z_t,-3),3)+3)/6` | 趋势置信度因子通过公式刻画Forecast-to-Fill: Benchmark-Neutral Alpha and Billion-Dollar Capacity in Gol… |
| 402 | 趋势资金净流入 | 通用 / 跨资产 | `NF_t=BuyFlow_t-SellFlow_t` | 以趋势资金主动净流入刻画资金方向，可截面排序选股。 |
| 403 | 跳跃后隐含波动响应因子 | 股指期货 / 期权 / 通用 / 跨资产 | `J_\tau=IV_{t+\tau}-IV_{t^-}` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 404 | 跳跃响应半衰期因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\tau_{1/2}=\ln(2)/\lambda` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 405 | 转债组合回撤防守因子 | 债券 / 利率 | `-\max_{u\in[t-20,t]}\left(\frac{NAV_{32,u}}{\max_{v\le u}NAV_{32,v}}-1\right)` | 转债组合回撤防守因子能够将来源文档中的组合净值、回撤时点、历史时点信息转化为可回测信号。 |
| 406 | 转债股性债性切换因子 | 债券 / 利率 | `\frac{\Delta C_{31,t}}{\Delta P_{31,t}+\epsilon_{31}}\mathbf{1}\{\Delta P_{31,t}>0\}` | 转债股性债性切换因子能够将来源文档中的正股变化、转债变化、平滑项信息转化为可回测信号。 |
| 407 | 转移熵 | A股 / 股票 | `Ehb(pt) \leq hB = Ehb(E[pt \| Gt-1]) \leq hb(P(Xt > 0))` | 当另一个流的信息能够改善条件预测时，转移熵将显著提高。 |
| 408 | 递推筹码分布 | 通用 / 跨资产 | `C_t(p)=C_{t-1}(p)(1-turn_t)+turn_t·1[p=avgP_t]` | 按换手率衰减旧筹码并将新增成交分配到当日均价。 |
| 409 | 量价选股复合 | 通用 / 跨资产 | `score=z(return)+z(NF)+z(turnover)` | 将收益、资金流和换手标准化后合成高阶量价分数。 |
| 410 | 隐含波动率 IV | 股指期货 / 期权 | `IV=σ solving C_BS(σ)=C_market` | 使Black–Scholes价格等于市场期权价格的波动率。 |
| 411 | 高频成交资金净流入绝对值 | A股 / 股票 | `nir_abs = \|active_buy - active_sell\|` | 高频成交资金净流入绝对值因子能够捕捉资金流动的剧烈程度，当资金流动越剧烈时，股票的未来收益表现越差。 |

## 周频 (Weekly)（44 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 151策略：ETF主动轮动残差因子 | ETF / 基金 / 通用 / 跨资产 | `B^{90}_{i,t}=\alpha_{i,t}-\bar\alpha_t` | 从ETF回归Alpha中扣除横截面平均值，形成相对Alpha残差并做多高残差品种。 |
| 2 | 151策略：ETF低R平方选择性因子 | ETF / 基金 / 通用 / 跨资产 | `B^{70}_{i,t}=1-R^2_{i,t}` | 以一减R平方定义ETF选择性，优先选择与共同因子相关性较低而Alpha较高的品种。 |
| 3 | 151策略：ETF回归Alpha因子 | ETF / 基金 / 通用 / 跨资产 | `B^{69}_{i,t}=R_{i,t}-\beta_{i,t}^{\top}F_t` | 用ETF收益减去因子暴露解释的部分提取回归Alpha，按Alpha排序形成行业或主题轮动信号。 |
| 4 | 151策略：商品Roll收益率因子 | 商品期货 / CTA | `B^{41}_t=\frac{F_{1,t}}{F_{2,t}}-1` | 用近月与次月期货价格比测量Backwardation或Contango，因子直接映射换月时的Roll收益方向。 |
| 5 | 151策略：商品交叉套保因子 | 商品期货 / CTA | `B^{52}_t=\Delta P^{target}_t-h_t\Delta P^{proxy}_t` | 当目标商品缺少流动期货时，以相关代理期货交叉套保，因子量化目标与代理价格变化的残差。 |
| 6 | 151策略：商品价值期限偏离因子 | 商品期货 / CTA | `B^{48}_t=\log(F_{1,t}/S_t)-\overline{\log(F_1/S)}` | 比较期货对现货的对数基差与历史均值，提取商品相对估值偏离并等待回归。 |
| 7 | 151策略：商品估值模型残差因子 | 商品期货 / CTA | `B^{50}_t=P^{mkt}_t-P^{model}_t` | 将市场期货价格与估值模型价格相减，构造模型误差因子并在残差收敛时交易。 |
| 8 | 151策略：商品偏度溢价因子 | 商品期货 / CTA | `B^{49}_t=\sigma^{put}_{t}-\sigma^{call}_{t}` | 以同一商品虚值看跌和看涨的隐含波动率差测量偏度溢价，捕捉尾部保险需求。 |
| 9 | 151策略：商品利率风险套保因子 | 债券 / 利率 | `B^{53}_t=\Delta V^{bond}_t-h_t\Delta V^{fut}_t` | 把利率敏感资产的价值变化与期货价值变化配对，提取套保后的净利率风险暴露。 |
| 10 | 151策略：商品反转收益因子 | 商品期货 / CTA | `B^{56}_t=-\frac{1}{N}\sum_{i=1}^{N}R_{i,t-1:t-T}` | 对过去窗口收益取负并等权聚合，在商品期货横截面上表达短期反转交易。 |
| 11 | 151策略：商品对冲投机压力差因子 | 商品期货 / CTA | `B^{46}_t=HP^{hedger}_t-HP^{spec}_t` | 将对冲者和投机者压力相减，识别两类参与者对Backwardation或Contango的分歧。 |
| 12 | 151策略：商品对冲者压力因子 | 商品期货 / CTA | `B^{44}_t=\frac{L^{hedger}_t}{L^{hedger}_t+S^{hedger}_t}` | 根据COT报告计算对冲者多头占比，高占比对应更强的商品套保需求和期限结构信息。 |
| 13 | 151策略：商品市场活动反转因子 | 商品期货 / CTA | `B^{57}_t=-z(\Delta V_t+\Delta OI_t)` | 把成交量和未平仓量的变化标准化后取负，识别交易活动激增后的价格反转。 |
| 14 | 151策略：商品投机者压力因子 | 商品期货 / CTA | `B^{45}_t=\frac{L^{spec}_t}{L^{spec}_t+S^{spec}_t}` | 计算投机者多头在总持仓中的比例，提取投机资金拥挤度并与未来商品收益关联。 |
| 15 | 151策略：商品日历价差标准化因子 | 商品期货 / CTA | `B^{55}_t=\frac{(F_{near,t}-F_{far,t})-\mu_t}{\sigma_t}` | 将日历价差减去滚动均值并除以滚动标准差，得到可跨商品比较的标准化价差信号。 |
| 16 | 151策略：商品期限结构斜率因子 | 商品期货 / CTA | `B^{42}_t=\frac{\log F_{n,t}-\log F_{1,t}}{T_n-T_1}` | 以对数远近月价格差除以期限距离构造期限结构斜率，区分库存紧张的Backwardation与宽松的Contango。 |
| 17 | 151策略：商品直接期货套保因子 | 商品期货 / CTA | `B^{51}_t=\Delta P^{spot}_t-h_t\Delta P^{fut}_t` | 用期货头寸抵消未来现货采购或销售价格变化，因子记录套保后剩余基差风险。 |
| 18 | 151策略：商品趋势动量因子 | 商品期货 / CTA | `B^{58}_t=\operatorname{sign}(R_{i,t-T:t})\frac{\|R_{i,t-T:t}\|}{\sigma_{i,t}}` | 按过去T期收益方向持仓，并用波动率归一化仓位，形成跨商品时间序列动量因子。 |
| 19 | 151策略：商品趋势风险调整因子 | 商品期货 / CTA | `B^{59}_t=\frac{\operatorname{sign}(R_{t-T:t})}{\sigma_t}\|R_{t-T:t}\|` | 将趋势方向与绝对收益结合后除以波动率，强调稳定趋势并抑制高波动品种的权重。 |
| 20 | 151策略：商品近远月价格比因子 | 商品期货 / CTA | `B^{43}_t=\log(F_{1,t}/F_{m,t})` | 使用近月对中远月的对数价格比捕捉库存和便利收益变化，适合做跨合约相对价值排序。 |
| 21 | 151策略：商品风险因子均衡权重 | 商品期货 / CTA | `B^{47}_t=\sum_{j=1}^{M}\frac{1/\sigma_{j,t}}{\sum_k1/\sigma_{k,t}}R_{j,t}` | 按各商品风险倒数分配权重，再聚合收益，降低单一能源或金属品种的波动集中度。 |
| 22 | 151策略：多资产趋势一致性因子 | 通用 / 跨资产 | `B^{72}_t=\frac{1}{M}\sum_{i=1}^{M}\operatorname{sign}(R_{i,t-T:t})` | 统计多资产过去窗口收益方向的一致性，信号越高表示跨资产趋势越同步。 |
| 23 | 151策略：指数成分波动离散因子 | 通用 / 跨资产 | `B^{73}_t=\sum_iw_i\sigma_{i,t}-\sigma_{I,t}` | 比较成分股加权隐含波动与指数隐含波动，提取指数期权相对成分期权的离散定价差。 |
| 24 | 151策略：指数目标波动权重因子 | 通用 / 跨资产 | `B^{76}_t=\frac{\sigma^*}{\sigma_t}` | 以目标波动率除以当前指数波动率设置风险资产权重，自动降低高波动期的配置。 |
| 25 | 151策略：指数相关性折价因子 | 通用 / 跨资产 | `B^{74}_t=\tilde\sigma_{I,t}^2-\sum_{i,j}w_iw_j\sigma_{i,t}\sigma_{j,t}\rho_{ij,t}` | 用成分波动和相关矩阵推导理论指数方差，再与市场指数波动比较，识别相关性溢价。 |
| 26 | 151策略：目标波动阈值换仓因子 | 通用 / 跨资产 | `B^{77}_t=\mathbf{1}_{\|\sigma_t-\sigma^*\|>\kappa}\frac{\sigma^*}{\sigma_t}` | 只有当实现波动偏离目标超过阈值时才调整权重，降低频繁再平衡和交易成本。 |
| 27 | 151策略：离散子组合波动因子 | 通用 / 跨资产 | `B^{75}_t=\sigma^{subset}_{t}-\sigma^{index}_{t}` | 只在选定成分子集上计算波动差，降低全指数交易成本并保留离散交易的核心相对价值。 |
| 28 | 151策略：能源Spark价差因子 | 商品期货 / CTA | `B^{60}_t=P^{product}_t-P^{crude}_t-P^{gas}_t` | 用成品油价格减去原油与天然气投入成本构造Spark或Crack类能源加工价差，捕捉炼化利润周期。 |
| 29 | PC2期限利差因子 | 债券 / 利率 | `\text{PC2} = \sum_{i=2Y}^{50Y} \lambda_i (y_i - \mu_i^{(252)}) / \sigma_i^{(252)}` | PC2期限利差因子反映长短端相对定价信息，当长短端相对定价偏离时，持有PC2暴露并在偏离收敛时获得收益。 |
| 30 | 公开市场净投放脉冲因子 | 债券 / 利率 | `\frac{OMO_{64,t}-\operatorname{median}_{20}(OMO_{64})}{\operatorname{MAD}_{20}(OMO_{64})+\epsilon_{64}}` | 公开市场净投放脉冲因子能够将来源文档中的净投放、滚动中位数、绝对中位差信息转化为可回测信号。 |
| 31 | 可转债持仓集中度风险因子 | 债券 / 利率 | `\sum_{j=1}^{M_{84}}w_{84,j,t}^{2}` | 可转债持仓集中度风险因子能够将来源文档中的个券权重、持仓数量、个券索引信息转化为可回测信号。 |
| 32 | 可转债行业权重约束因子 | 债券 / 利率 | `\min\left(w_{82,j,t},\frac{L_{82}}{\sum_{k\in j}w_{82,k,t}}w_{82,j,t}\right)` | 可转债行业权重约束因子能够将来源文档中的个券权重、行业上限、行业索引信息转化为可回测信号。 |
| 33 | 周度换仓资金流动量因子 | 通用 / 跨资产 | `\sum_{h=1}^{4}2^{-h}R_{8,t-h}^{flow}` | 周度换仓资金流动量因子能够将来源文档中的历史流量收益、滞后周数、衰减权重信息转化为可回测信号。 |
| 34 | 商业净多持仓 | 通用 / 跨资产 | `CommNet_t = Long_t^{commercial}-Short_t^{commercial}` | 商业套保参与者净多持仓，反映产业资金方向。 |
| 35 | 市场情绪得分因子 | 通用 / 跨资产 | `0.5z_{75,t}^{breadth}+0.3z_{75,t}^{volume}+0.2z_{75,t}^{advance}` | 市场情绪得分因子能够将来源文档中的涨跌广度、成交量情绪、上涨强度信息转化为可回测信号。 |
| 36 | 投机多头占比 | 通用 / 跨资产 | `SpecLong_t = \frac{Long_t^{managed}}{OI_t^{managed}}` | 投机多头占比通过公式刻画宏观经济深度报告：当宏大叙事遇到微观持仓：基于CFTC数据的黄金择时策略中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 37 | 期债风险偏好综合评分因子 | 债券 / 利率 | `0.4z_{28,t}^{liq}+0.35z_{28,t}^{sent}-0.25z_{28,t}^{infl}` | 期债风险偏好综合评分因子能够将来源文档中的流动性评分、情绪评分、通胀评分信息转化为可回测信号。 |
| 38 | 期限可预测系数因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\beta_T=\mathrm{Cov}(\sigma_T,\hat\sigma_T)/\mathrm{Var}(\hat\sigma_T)` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 39 | 滚动隐含波动率预测误差因子 | 股指期货 / 期权 / 通用 / 跨资产 | `FE_t=\sigma_t-\hat\sigma_t` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 40 | 滚动预测R平方因子 | 股指期货 / 期权 / 通用 / 跨资产 | `R^2_{OOS}=1-\mathrm{SSE}/\mathrm{SST}` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |
| 41 | 行业涨跌趋势共识因子 | 通用 / 跨资产 | `\frac{1}{N_{73,t}}\sum_{i=1}^{N_{73,t}}\mathbf{1}\{R_{73,i,t}^{20d}>0\}` | 行业涨跌趋势共识因子能够将来源文档中的行业数、行业收益、行业索引信息转化为可回测信号。 |
| 42 | 行业趋势与情绪背离因子 | 通用 / 跨资产 | `z_{76,t}^{trend}-z_{76,t}^{sentiment}` | 行业趋势与情绪背离因子能够将来源文档中的趋势分数、情绪分数、时点信息转化为可回测信号。 |
| 43 | 行业趋势拐点因子 | 通用 / 跨资产 | `\Delta Trend_{74,t}=Trend_{74,t}-Trend_{74,t-1}` | 行业趋势拐点因子能够将来源文档中的趋势分数、前期趋势、差分算子信息转化为可回测信号。 |
| 44 | 跨商品波动率共性因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\mathrm{Corr}(\Delta\sigma_i,\Delta\sigma_j)` | Higher values indicate stronger option-implied volatility risk or dispersion signal. |

## 月频 (Monthly)（36 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 151策略：CDS基差均值回归因子 | 股指期货 / 期权 / 债券 / 利率 | `B^{33}_t=s^{CDS}_t-(y^{bond}_t-r^f_t)` | 用CDS利差减去债券相对无风险利差得到基差，负基差表示债券相对便宜，正基差表示CDS相对昂贵。 |
| 2 | 151策略：CDS对冲分层Carry因子 | 债券 / 利率 | `B^{37}_t=c^{tranche}_t-h_t s^{CDS}_t` | 以CDS利差对冲分层信用敞口，提取分层Carry与保险成本之间的净差。 |
| 3 | 151策略：ETF双动量 | ETF / 基金 | `M_{j,T}=\prod_{t=1}^{T}(1+R_j(t))-1,\\\mathrm{Signal}_j=\mathbb{I}(M_{j,T}>0)` | 151策略：ETF双动量通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 4 | 151策略：FX动量Carry合成因子 | 通用 / 跨资产 | `B^{81}_t=\frac{1}{N}\sum_{i=1}^{N}(m_{i,t}+d_{i,t})` | 把各货币的价格动量分数与远期折价Carry相加，等权形成FX动量与Carry合成排序。 |
| 5 | 151策略：MBS提前偿付凸性因子 | 债券 / 利率 | `B^{38}_t=\frac{\partial P^{MBS}_t}{\partial R^{swap}_t}+\lambda\frac{\partial^2P^{MBS}_t}{\partial (R^{swap}_t` | 用MBS价格对五年掉期利率的一阶和二阶导数刻画久期及负凸性，反映利率下降触发再融资的提前偿付风险。 |
| 6 | 151策略：久期美元中性蝶式因子 | 债券 / 利率 | `B^{25}_t=P_1+P_3-P_2,\quad P_1D_1+P_3D_3-P_2D_2=0` | 以零成本和久期美元中性约束配置两端Barbell并做空中段Bullet，因子专注收益率曲线曲率而隔离平行移动。 |
| 7 | 151策略：五五蝶式曲率因子 | 债券 / 利率 | `B^{26}_t=0.5y_{T_{1,t}}-y_{T_{2,t}}+0.5y_{T_{3,t}}` | 对短、中、长三点收益率做五五加权，提取中点相对两端的曲率变化，适用于曲线形状交易。 |
| 8 | 151策略：价值B/P | A股 / 股票 | `\mathrm{B/P}_i=\frac{\mathrm{Book}_i}{\mathrm{MarketCap}_i}` | 151策略：价值B/P通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 9 | 151策略：价格动量 | 通用 / 跨资产 | `R_i(t)=\frac{P_i(t+1)}{P_i(t)}-1\\R_{i,\mathrm{acum}}=\prod_{t=S}^{S+T-1}(1+R_i(t))-1` | 151策略：价格动量通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 10 | 151策略：低波动异常 | A股 / 股票 | `\sigma_i=\sqrt{\frac{1}{T-1}\sum_{t=1}^{T}(R_i(t)-\bar R_i)^2}` | 151策略：低波动异常通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 11 | 151策略：债券Carry票息滚动因子 | 债券 / 利率 | `B^{31}_t=c_t-y_t\Delta t+\Delta P_{roll,t}` | 将票息收入、收益率变化造成的价格损益和滚动价格变化合并，提取持有债券的Carry与Roll收益。 |
| 12 | 151策略：债券价值收益率倒数因子 | 债券 / 利率 | `B^{30}_t=\frac{1}{y_t}-\frac{1}{\bar y_t}` | 比较当前收益率倒数与历史均值倒数，强调相对便宜债券的估值修复潜力。 |
| 13 | 151策略：债券低风险波动因子 | 债券 / 利率 | `B^{29}_t=-\sqrt{\frac{1}{n-1}\sum_{j=1}^{n}(r_{t-j}-\bar r)^2}` | 以债券收益率变动的历史标准差取负，形成低风险偏好因子，优先配置波动更小的债券。 |
| 14 | 151策略：全球固定收益Carry因子 | 债券 / 利率 | `B^{87}_t=\sum_{i=1}^{N}w_i(y_{i,t}-r^f_t)` | 将各国债券收益率相对全球无风险利率的超额Carry按权重聚合，形成全球固定收益配置信号。 |
| 15 | 151策略：全球通胀对冲因子 | 通用 / 跨资产 | `B^{86}_t=R^{realasset}_t-\beta_\pi\pi_t` | 以实际资产收益减通胀率暴露构造全球通胀对冲残差，评估资产在通胀冲击下的保护能力。 |
| 16 | 151策略：分层对冲Carry因子 | 债券 / 利率 | `B^{36}_t=c^{tranche}_t-h_t c^{index}_t` | 持有分层产品并用指数工具按对冲比率抵消系统信用风险，因子保留分层Carry净收益。 |
| 17 | 151策略：到期加权蝶式曲率因子 | 债券 / 利率 | `B^{28}_t=\frac{T_3-T_2}{T_3-T_1}y_{T_{1,t}}-y_{T_{2,t}}+\frac{T_2-T_1}{T_3-T_1}y_{T_{3,t}}` | 按期限距离加权两端收益率构造零一阶插值残差，因子直接测量中段相对到期结构的曲率偏离。 |
| 18 | 151策略：可转债Delta对冲因子 | 债券 / 利率 | `B^{39}_t=V^{conv}_t-h_tS_t,\quad h_t=\Delta_t C` | 买入低估可转债并按Delta乘转换比率卖空股票，因子衡量转换价值与对冲后净敞口。 |
| 19 | 151策略：可转债OAS收敛因子 | 债券 / 利率 | `B^{40}_t=OAS^{long}_t-OAS^{short}_t` | 同时买入高OAS可转债并卖出低OAS可转债，因子在同发行人利差收敛时获利。 |
| 20 | 151策略：回归加权蝶式残差因子 | 债券 / 利率 | `B^{27}_t=y_{T_{2,t}}-\alpha-\beta y_{T_{1,t}}-\gamma y_{T_{3,t}}` | 用历史回归估计中段收益率由两端解释的部分，因子取实际中段与回归预测的残差以捕捉曲线回归。 |
| 21 | 151策略：国债Barbell两端凸性因子 | 债券 / 利率 | `B^{24}_t=w_1D_1+w_3D_3-w_2D_2` | Barbell组合在短端和长端持仓并压低中段，因子以两端久期与中段久期差刻画曲率暴露。 |
| 22 | 151策略：国债Bullet期限集中因子 | 债券 / 利率 | `B^{23}_t=\sum_i w_i y_i\mathbf{1}_{\{T_i\approx T^*\}}` | 将债券配置集中在单一目标到期点，因子提取期限暴露的集中度，便于与分散期限组合比较利率敏感度。 |
| 23 | 151策略：宏观动量状态因子 | 通用 / 跨资产 | `B^{85}_t=\sum_{j=1}^{M}w_j\operatorname{sign}(\Delta X_{j,t-T:t})` | 聚合多个宏观变量在形成期内的变化方向，构造宏观动量状态并用于跨资产配置。 |
| 24 | 151策略：掉期利差套利因子 | 债券 / 利率 | `B^{34}_t=r^{swap}_t-y^{Treasury}_t` | 以同期限利率掉期固定端减国债收益率构造掉期利差，因子捕捉两类利率工具的相对定价收敛。 |
| 25 | 151策略：收益率曲线陡峭化价差因子 | 债券 / 利率 | `B^{32}_t=y_{T_{L,t}}-y_{T_{S,t}}` | 计算同一发行人长短期限收益率差，配合利率方向判断陡峭化或平坦化，形成曲线斜率信号。 |
| 26 | 151策略：残差动量 | 通用 / 跨资产 | `R_i(t)=\alpha_i+\beta_i^{\mathsf T}F(t)+\epsilon_i(t),\\M_i=\sum_{t=S}^{S+T-1}\epsilon_i(t)` | 151策略：残差动量通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 27 | 151策略：美元利差Carry因子 | 通用 / 跨资产 | `B^{80}_t=\frac{1+r_dT}{1+r_fT}-1` | 以国内外利率差构造美元远期Carry，反映高息货币相对低息货币的预期收益。 |
| 28 | 151策略：行业ETF动量轮动 | ETF / 基金 | `M_j(T)=\prod_{t=1}^{T}(1+R_j(t))-1` | 151策略：行业ETF动量轮动通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 29 | 151策略：隐含波动率选股 | 股指期货 / 期权 / 通用 / 跨资产 | `\Delta\sigma_{i,\mathrm{impl}}=\sigma_{i,\mathrm{impl}}(t)-\sigma_{i,\mathrm{impl}}(t-1)` | 151策略：隐含波动率选股通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 30 | 151策略：高级与次级分层Carry因子 | 债券 / 利率 | `B^{35}_t=s^{senior}_t-s^{mezz}_t` | 比较同一结构化信用产品高级与夹层的利差Carry，识别分层风险补偿的相对宽度。 |
| 31 | ETF持仓集中度因子 | A股 / 股票 / ETF / 基金 | `\text{HHI}_{i,t} = \sum_{f} \pi_{i,f,t}^2` | 高HHI值的个股主要由单一行业/主题ETF配置，资金集中，或更受益于主题/概念行情的演绎；低HHI值的个股被多个ETF共同覆盖，市场认可度高，机构共识强。 |
| 32 | TREND趋势指标 | A股 / 股票 | `\text{TREND} = \sum_{i=1}^{12} \beta_i \cdot \frac{\text{MA}_{i}}{P_t} \quad \text{其中} \quad \beta_i = \text{回` | TREND趋势指标通过结合不同周期的移动平均线，并利用回归系数生成趋势信号，捕捉股票的长期趋势。 |
| 33 | 房屋新开工面积累计同比 | 商品期货 / CTA | `\text{累计同比} = \frac{\text{本期房屋新开工面积} - \text{去年同期房屋新开工面积}}{\text{去年同期房屋新开工面积}} \times 100\%` | 房屋新开工面积累计同比因子捕捉螺纹钢等黑色金属的需求变化，当房屋新开工面积累计同比上升时，预期螺纹钢等黑色金属的需求将增加。 |
| 34 | 期权择时收益风险比因子 | 股指期货 / 期权 / 通用 / 跨资产 | `\frac{E[R_{88,t}^{opt}]}{\sqrt{E[(R_{88,t}^{opt}-\bar R_{88})^2]}+\epsilon_{88}}` | 期权择时收益风险比因子能够将来源文档中的期权收益均值、收益均值、平滑项信息转化为可回测信号。 |
| 35 | 期货指数滚动换月成本因子 | 商品期货 / CTA | `\sum_{j=1}^{3}\frac{F_{71,t_j}^{roll}-F_{71,t_j}^{spot}}{F_{71,t_j}^{spot}}` | 期货指数滚动换月成本因子能够将来源文档中的换月价格、现货价、换月时点信息转化为可回测信号。 |
| 36 | 联储流动性支持指标 | 通用 / 跨资产 | `\text{联储流动性支持指标} = \frac{\text{资产负债表规模变化}}{\text{总资产规模}}` | 当联储流动性支持指标上升时，表明央行流动性支持增强，市场流动性预期扩张；当联储流动性支持指标下降时，表明央行流动性支持减弱，市场流动性预期收缩。 |

## 季频 / 事件 / 其他（6 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 151策略：并购事件价差因子 | A股 / 股票 | `B^{61}_t=P^{deal}_t-P^{target}_t` | 以并购现金报价与目标公司市场价格的差额构造事件驱动的风险套利因子，捕捉交易完成概率与时间价值。 |
| 2 | 151策略：盈利动量 | 通用 / 跨资产 | `\mathrm{SUE}_i=\frac{E_i-E_i^{\prime}}{\sigma_i}` | 151策略：盈利动量通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 3 | 151策略：经济公告意外因子 | 通用 / 跨资产 | `B^{88}_t=\frac{A_t-E_t}{\sigma_{surprise,t}}` | 以公告实际值减调查预期并用历史意外波动标准化，形成事件驱动的宏观交易因子。 |
| 4 | 保护区间宽度因子 | 通用 / 跨资产 | `\frac{K^{cap}_{43}-K^{floor}_{43}}{S_{43,0}}` | 保护区间宽度因子能够将来源文档中的上限执行价、下限执行价、初始价格信息转化为可回测信号。 |
| 5 | 季度时钟开盘收益因子 | A股 / 股票 / 商品期货 / CTA | `L^{qret}_t=\operatorname{mean}(r_t\mid minute(t)\bmod 15=0)` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验季度时钟开盘收益因子对后续收益、波动或流动性状态的解释能力。 |
| 6 | 股权永续除息事件补偿因子 | A股 / 股票 / 商品期货 / CTA | `P^{divatom}_t=\frac{-D_t}{P^{mark}_t-D_t}\mathbf{1}_{exdate}` | 该永续合约从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验股权永续除息事件补偿因子对后续收益、波动或流动性状态的解释能力。 |
