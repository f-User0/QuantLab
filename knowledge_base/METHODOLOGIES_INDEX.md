# QuantLab · 研究与构造方法论目录

> 共收录 234 条量化建模、因子挖掘、特征筛选、回测评估与技术分析方法论。

## 按数据频率导航

- **逐笔 / Tick**：65 条
- **分钟频 (1m~30m)**：86 条
- **小时频 (1h~4h)**：8 条
- **日频 (Daily)**：64 条
- **周频 (Weekly)**：8 条
- **月频 (Monthly)**：3 条

## 逐笔 / Tick（65 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 151策略：股票做市构造 | A股 / 股票 | `\mathrm{Rule}=\begin{cases}\mathrm{buy},&\mathrm{trade}=\mathrm{bid}\\\mathrm{sell},&\mathrm{trade}=\mathrm{as` | 151策略：股票做市构造通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 2 | AI赋能因子改进全流程 | A股 / 股票 | `\text{AI赋能因子改进过程涉及以下步骤：} \text{第一步：输入特征/张量构造与样本滚动切分防前视口径：} \text{输入特征包括分钟行情数据、逐笔成交数据、逐笔委托数据与盘口数据。} \text{样本滚动切` | 通过AI技术改进量化因子，能够从大量市场微观结构知识中筛选出有效交易信号，辅助因子代码编写、参数化族设计及多版本变体生成，并结合回测结果持续迭代优化。 |
| 3 | Alpha与情绪融合 Alpha-sentiment blend | A股 / 股票 / 商品期货 / CTA | `\widehat y_t=\sum_iw_i\alpha_{i,t}+\sum_jv_js_{j,t}` | Alpha与情绪融合能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 4 | DAgger 训练与影响加权损失函数 | 海外股票 / 期货 | `\min_{\theta} \sum_{i=1}^{N} w_i (\hat{A}_i - A_i)^2` | 通过DAgger训练和影响加权损失函数，可以有效减少模型预测误差，提高高频交易中的取消订单位置预测精度。 |
| 5 | Hawkes事件强度 Hawkes event intensity | 通用 / 跨资产 | `\lambda_i(t)=\mu_i(t)+\sum_j\int_0^t\phi_{ij}(t-s)dN_j(s)` | Hawkes事件强度能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 6 | Hawkes过程模型在订单簿事件和状态变量动态中的应用 | 通用 / 跨资产 | `\eta_{\text{IS}} \sim \Pi_\eta(\hat{\eta}_{\text{IS}}) \quad \kappa_{\text{IS}} \sim \Pi_\kappa(\hat{\kappa}_{` | 引入Hawkes过程模型能够更准确地模拟订单簿事件和状态变量的动态变化，从而提高高频交易策略的预测精度。 |
| 7 | KeyPeriod逐笔改进分钟因子流程 | 通用 / 跨资产 | `F_t = g(\{trade_i\}_{i\in KeyPeriod_t})` | 先按量价阈值识别日内重点时段，再用逐笔订单聚合构造Level 2因子。 |
| 8 | Level-2订单流重建流程 | 通用 / 跨资产 | `OF_t=\sum_{i=1}^{N_t} sign_i\,v_i` | 依据逐笔成交方向重建订单流并累加成交量得到净压力序列。 |
| 9 | Level2逐笔委托三维图像编码方法 | A股 / 股票 / 商品期货 / CTA | `Z_t=\operatorname{ViT}(I_t^{\mathrm{trade}},I_t^{\mathrm{order}})` | 对微观成交、盘口或技术状态进行结构化编码，可以提高短周期预测信号的可复现性。 |
| 10 | PAR-FM动作残差 PAR-FM action residual | 通用 / 跨资产 | `Y=Y_0+R(x, a, \epsilon)` | PAR-FM动作残差能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 11 | 买卖价差自激动态建模框架 | A股 / 股票 / 商品期货 / CTA | `S_t=S_0+\sum_{k=1}^{K}k\,S_t^{+k}-\sum_{k=1}^{K}k\,S_t^{-k}` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 12 | 分钟至逐笔高频因子分层构建方法 | 通用 / 跨资产 | `Q_{m}=\sum_{r\in\{1m,tick\}}\omega_{r}Q_{r}` | 分钟至逐笔高频因子分层构建方法能够将来源文档中的综合因子、层级权重、层级信号信息转化为可回测信号。 |
| 13 | 加密货币微结构SHAP特征重要性解释框架 | 债券 / 利率 / 通用 / 跨资产 | `\text{SHAP}(f, x) = \sum_{S \subseteq \mathcal{F}} \phi_S(x) \cdot \mathbb{I}(S \subseteq x)` | The hypothesis is that a compact set of features engineered from tick-level order book an… |
| 14 | 加密货币微结构特征CatBoost探索性建模框架 | 债券 / 利率 / 通用 / 跨资产 | `\min_{\theta} \mathcal{L}(\theta) + \lambda \sum_{i} \mathcal{R}(f_i)` | The introduction of CatBoost allows for robust feature selection in cryptocurrency micros… |
| 15 | 加权信号可信度指数 Weighted SCI | 通用 / 跨资产 | `SCI(\alpha)=P^\alpha F^{1-\alpha}` | 加权信号可信度指数能够压缩1m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 16 | 动态窗口法与固定窗口法的对比 | A股 / 股票 | `1. \text{瞬时委托强度} = \frac{\text{短期滚动观测窗口内的总委托量}}{\text{窗口时长}} \\ 2. \mu = \frac{1}{N} \sum_{i=1}^{N} \text{瞬时委托` | 动态窗口法通过双阈值状态机实现相对异常检测，能够有效克服固定窗口法的统计偏差，提供更公平的订单聚集事件识别 |
| 17 | 动态竞争风险框架下的填单时机优化 | 海外股票 / 期货 | `L_{total} = L_1 + \alpha L_2 + \beta L_3` | 通过动态竞争风险框架下的填单时机优化方法，可以有效解决填单时机选择中的不利选择问题，提高交易效率和收益。 |
| 18 | 动态规划储能策略 Dynamic-programming storage policy | 通用 / 跨资产 | `V_t(s)=max_a[r(s,a)+V_{t+1}(s)]` | 动态规划储能策略能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 19 | 国债期货盘口事件流重建方法 | 债券 / 利率 | `OF_t=\sum_{e\in E_t}sign_e\,size_e\,\mathbf1_{price_e\in L_t}` | 将限价簿更新按新增、撤单和成交事件分类，保留价格档位与方向后聚合成可回放的订单流事件序列。 |
| 20 | 基于Level 2数据的跳跃因子构建逻辑 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{t=1}^{T} (y_t - \hat{y}_t)^2 + \lambda \sum_{i=1}^{N} \|w_i\|` | 通过高频Level 2数据中的逐笔成交数据，构建股价跳跃相关因子，可以有效捕捉股价跳跃带来的信息冲击，从而提高选股效果。 |
| 21 | 基于Level-2订单簿的在线队列位置估计 | A股 / 股票 / 海外股票 / 期货 | `\Delta \text{error} = \text{error}_{\text{full}} - \text{error}_{\text{without feature}}` | 通过重新训练模型来评估各个特征的重要性，可以有效提高高频交易中队列位置估计的准确性。 |
| 22 | 基于局部时间的PropAMM与CFMM对比 | 通用 / 跨资产 | `\int \sqrt{L} \psi(h/\sigma \sqrt{L})` | 通过局部时间比较PropAMM与CFMM的LVR，可以更精确地评估流动性提供者的流动性价值。 |
| 23 | 基于撤单行为的机构交易识别 | A股 / 股票 | `ACVR = \frac{\text{算法交易撤单量}}{\text{全部撤单量}} \quad \text{和} \quad ACCR = \frac{\text{算法交易撤单笔数}}{\text{全部撤单笔数}}` | 通过特定时间点的撤单行为识别算法交易，提高机构行为特征的可识别性，相比传统基于订单量或价格变动的特征挖掘方法，该方法论利用了撤单行为的规律性，以增强因子挖掘的准确性。 |
| 24 | 基于时间依赖Brier分数的预测模型 | A股 / 股票 / 海外股票 / 期货 | `\int_{0}^{Tmax} IBS_k = \frac{1}{Tmax} \sum_{i=1}^{M} w_i \left( \frac{\sum_{t=1}^{Tmax} BS_{td_k}(t) \left( \` | 引入时间依赖Brier分数可以提高模型在高频交易环境中的预测性能，特别是在毒性检测和填单时机预测方面。 |
| 25 | 基于相对订单簿表示的模型性能评估框架 | 通用 / 跨资产 | `\min_{\theta} \mathcal{L}(\theta) = -\frac{1}{Ntrain} \sum_{t=1}^{Ntrain} \log \hat{p}_{t,Y_t}` | 引入相对订单簿表示能够提高模型在不同市场状态下的预测准确性与稳定性。 |
| 26 | 基于订单流不平衡的预测性能评估 | 通用 / 跨资产 | `\text{corr}(\mu_h, r) = \text{corr}(\text{prediction}, \text{forward mid return})` | 该模型在高频交易中的预测性能优于传统线性模型和非线性模型，特别是在较短时间窗口内表现更佳。 |
| 27 | 基于订单流特征的可解释回测框架 | 商品期货 / CTA / 通用 / 跨资产 | `\text{SHAP}(f, x) = \sum_{S \subseteq \mathcal{F}} \phi_S(x) \cdot \mathbb{I}(S \subseteq x)` | 通过保守的交易执行框架，短期预测的经济意义得以验证，表明预测信号在合理阈值下具有可交易性。 |
| 28 | 基于订单簿数据的特征生成与探索性数据分析 | 商品期货 / CTA | `\text{VWM} = \frac{\sum_{i=1}^{n} (p_i \cdot v_i)}{\sum_{i=1}^{n} v_i}` | 通过生成成交量加权平均价格（VWM）等特征，并排除潜在的跳跃性移动和市场休市期间的价格差异，可以提高高频金融时间序列的预测能力。 |
| 29 | 基于订单簿数据的自适应学习模型 | 通用 / 跨资产 | `yt+1\|t = ct + g1,t(p, d)yt + g2,t(q)\hat{\varepsilon}_t(h) + g3,t(xt)` | 通过自适应调整模型参数和特征选择，可以有效提高高频金融时间序列的预测精度。 |
| 30 | 基于订单簿数据的高频交易回测评估 | 通用 / 跨资产 | `\text{SR} = \frac{\text{mean}(\text{PLday}_d)}{\text{sd}(\text{PLday}_d)}` | 通过夏普比率等指标评估模型的交易性能，可以有效识别模型的盈利能力与风险控制能力 |
| 31 | 基于高频率交易数据的特征重要性评估 | A股 / 股票 | `\text{MDA} = \frac{AO - AP}{3}` | 通过计算特征重要性指标（如MDA），可以有效评估模型的预测能力，特别是在高频率交易数据中的市场微观结构变量的有效性。 |
| 32 | 基于高频资金流数据的ETF轮动策略特征筛选 | ETF / 基金 | `\text{ETF}_{\text{资金流}} = \sum_{i=1}^{N} w_i \cdot \text{个股}_{i,\text{资金流}}` | 高频资金流数据能够有效捕捉市场资金流动的细微变化，通过构建多维度资金流指标并进行截面与时序变换，可以挖掘出有效的ETF轮动因子。 |
| 33 | 多变量仿真预测 Multivariate simulation forecasting | 通用 / 跨资产 | `Y_{t+h}=F(X_t)` | 多变量仿真预测能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 34 | 多时间尺度订单流连续时间扫描预测框架 | 通用 / 跨资产 | `\Delta eff_i = \text{softplus}(W\Delta \tilde{x_i} + w_t \log(1 + \Delta t_i/\tau_0)), \quad a_i = \exp(-\Delt` | 通过融合连续时间扫描技术，可以实现更精确的多时间尺度订单流预测，相比传统线性模型或基线权重，能够显著提升预测精度与稳定性。 |
| 35 | 小时级CTA信号标准化方法 | 商品期货 / CTA | `z_t=\frac{x_t-\operatorname{EWMA}_{L}(x_t)}{\operatorname{EWMA}_{L}(\|x_t-\operatorname{EWMA}_{L}(x_t)\|)+\eps` | 先以小时行情构造快慢趋势、盘口和波动信号，再用因果EWMA估计尺度并标准化，最后按横截面排序执行CTA组合。 |
| 36 | 平方根冲击、订单不平衡与波动率统一分析框架 | A股 / 股票 / 商品期货 / CTA | `I(V)=Y\sigma\sqrt{V/V_D}` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 37 | 强化学习做市方法 | 商品期货 / CTA | `a_t∈{bid limit, ask limit, none}; state=(inventory,volatility,spread,OBI,ΔInvValue)` | Build tick-level state from LOB and inventory, train RL policy with execution and invento… |
| 38 | 微价格预测LoRA微调方法 | 通用 / 跨资产 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} \text{cross-entropy}(y_i, \hat{y}_i)` | 通过LoRA技术对预训练的生成模型进行微调，可以提高预测未来微价格及其波动性的准确性。 |
| 39 | 日内GARCH模型处理不规则观测时间与同时交易 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{n} \left[ \pi + (1 - \pi) \exp(-\|\mu_i\| - \delta_i) I_0 \lef` | 通过引入零膨胀Skellam分布和时间序列平滑样条模型，该模型能够更准确地捕捉交易持续时间和价格波动之间的关系，并且能够处理零交易持续时间的问题。 |
| 40 | 日内技术信号摩擦后评估方法 | 通用 / 跨资产 | `R_{net}=\sum_{t=1}^{T}(r_ts_t-c\|s_t-s_{t-1}\|)_{m7}` | 统一的数据处理与验证流程能够把论文中的高频机制稳定转化为可复现实验接口。 |
| 41 | 时间混合模型权重 Temporal mixture weighting | 通用 / 跨资产 | `\hat p(y)=\sum_{m=1}^M\pi_m(t)p_m(y)` | 时间混合模型权重能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 42 | 沪深300股指期货订单流冲击随机价格动力学框架 | A股 / 股票 / 股指期货 / 期权 | `I_k=\sum_{n=N(t_{k-1})+1}^{N(t_k)}e_n` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 43 | 流动性冲击事件识别与因子筛选流程 | A股 / 股票 | `定义流动性冲击事件如下： \begin{cases} \text{委托量事件} & \text{若某笔委托单的委托量大于当日该股所有买入或卖出挂单量的90分位数} \\ \text{撤单事件} & \text{若某笔撤单` | 引入流动性冲击事件识别机制，能够有效挖掘出与传统因子低相关的高频量价因子，提高选股模型的预测能力。 |
| 44 | 相对订单簿表示下的概率中间价预测模型 | A股 / 股票 / 海外股票 / 期货 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{t} \left( \log \left( \frac{p_t}{1 - p_t} \right) - y_t \log p_t - (` | 通过相对订单簿表示（Rrel）和活动-方向NLL分解，可以提高模型在不同市场和股票上的泛化能力。 |
| 45 | 相对订单簿表示下的特征选择与模型结构优化 | A股 / 股票 | `\text{Rrel} = \frac{qs_{u,k}}{median_u(D_u)}` | 引入相对订单簿表示Rrel可以有效优化特征选择，提高模型预测性能。 |
| 46 | 策略梯度更新 Policy-gradient update | A股 / 股票 / 商品期货 / CTA | `\theta\leftarrow\theta+\eta\nabla_\theta J(\theta)` | 策略梯度更新能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 47 | 自演化因子挖掘 Self-evolving factor mining | A股 / 股票 / 商品期货 / CTA | `\alpha_t=Program(OHLCV_{t-\tau:t})` | 自演化因子挖掘能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 48 | 订单流信息传输检验方法 | 通用 / 跨资产 | `TE_{X\to Y}=I(Y_{t+1};X_t\mid Y_t)_{m9}` | 统一的数据处理与验证流程能够把论文中的高频机制稳定转化为可复现实验接口。 |
| 49 | 订单簿多层队列状态建模方法 | 通用 / 跨资产 | `s_t=(q^{bid}_{1:J,t},q^{ask}_{1:J,t})_{m2}` | 统一的数据处理与验证流程能够把论文中的高频机制稳定转化为可复现实验接口。 |
| 50 | 订单簿深度与交易成本联合测算方法 | 通用 / 跨资产 | `Cost_t=\frac{A_t-B_t}{M_t}+\gamma\frac{1}{D_t+\epsilon}` | 订单簿深度与交易成本联合测算方法能够将来源文档中的成本指标、卖一价、买一价信息转化为可回测信号。 |
| 51 | 订单规模驱动的队列反应模型框架 | A股 / 股票 / 商品期货 / CTA | `q_t=(q_t^b,q_t^a)` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 52 | 语义因子门控 Semantic factor gate | A股 / 股票 / 商品期货 / CTA | `g_i=\sigma(\phi_{i,context,t})` | 语义因子门控能够压缩5m级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 53 | 逐笔做市马尔可夫决策方法（MDP） | A股 / 股票 / 商品期货 / CTA | `Q(s_{t,a,t})\leftarrow Q(s_{t,a,t})+\alpha[r_{t+1}+\gamma\max_aQ(s_{t+1},a)-Q(s_{t,a,t})]` | 逐笔做市马尔可夫决策方法（MDP）通过公式刻画Integrating Tick-level Data and Periodical Signal for High-frequen… |
| 54 | 逐笔成交资金流与事件特征Transformer构建方法 | A股 / 股票 / 商品期货 / CTA | `\hat r_{t+1}=\operatorname{Transformer}(X_{t-L+1:t})` | 对微观成交、盘口或技术状态进行结构化编码，可以提高短周期预测信号的可复现性。 |
| 55 | 逐笔数据清洗与时间键物化方法 | 通用 / 跨资产 | `\operatorname{key}(x_t)=\lfloor t/\Delta t\rfloor_{m1}` | 统一的数据处理与验证流程能够把论文中的高频机制稳定转化为可复现实验接口。 |
| 56 | 量价指纹模型的迭代与协同建模 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} \left( \log \mathbb{P}(Y_i \| X_i; \theta) \right)` | 通过分离行为表征与收益预测职责，提高模型在不同市场环境下的适应能力。 |
| 57 | 队列反应神经点过程方法 | 通用 / 跨资产 | `\lambda_i(t)=\exp(\beta_i^\top s_t)_{m6}` | 统一的数据处理与验证流程能够把论文中的高频机制稳定转化为可复现实验接口。 |
| 58 | 队列敏感冲击传播核的被动市场冲击校准框架 | A股 / 股票 / 商品期货 / CTA | `Z_t=\int_0^t\xi(t-s)\,dD_s` | The cited signal or model captures order-flow and liquidity dynamics affecting prices or… |
| 59 | 限价订单簿价格形成分析 | 通用 / 跨资产 | `P_t = Bid_t + Ask_t + Depth_t` | 从限价订单簿报价和深度变化分析价格形成与流动性。 |
| 60 | 验证队列位置 Verified queue position | 通用 / 跨资产 | `pos_i=\sum_{j<i}q_j` | 验证队列位置能够压缩tick级订单流、价格或能源状态中的短期信息差，其极端读数应与下一持有窗口的收益、冲击成本或调度价值存在稳定关系。 |
| 61 | 高频交易中订单簿冲击统计建模 | 通用 / 跨资产 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - \hat{y}_i)^2` | 引入订单簿冲击统计建模，能够更准确地预测高频交易中的价格变化，从而优化交易策略。 |
| 62 | 高频交易订单转换动态的Markov链建模与G-test独立性检验 | A股 / 股票 | `G = 2 \sum_{i,j} (O_{ij} \log \frac{O_{ij}}{E_{ij}})` | 高频交易中的订单转换动态存在显著的依赖性，通过Markov链模型和G-test独立性检验可以有效识别和量化这种依赖性。 |
| 63 | 高频价格聚类混合分布方法 | 通用 / 跨资产 | `P(P_t=p)=\sum_{k=1}^{K}\pi_k f_k(p)_{m5}` | 统一的数据处理与验证流程能够把论文中的高频机制稳定转化为可复现实验接口。 |
| 64 | 高频收益多尺度聚合方法 | 通用 / 跨资产 | `\frac{1}{M}\sum_{m=1}^{M}w_mr_{m,t}` | 统一的数据处理与验证流程能够把论文中的高频机制稳定转化为可复现实验接口。 |
| 65 | 高频资金流指标挖掘 | A股 / 股票 | `构建综合资金流指标 = \sum_{i=1}^{5} w_i \cdot F_i` | 引入高频资金流指标能够稳定优于传统基线方法，通过结合公募资金、ETF资金、融资融券资金、境外资金及高频订单资金等维度，构建综合资金流指标，以捕捉市场短期行为和情绪特征，为选股策略… |

## 分钟频 (1m~30m)（86 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 1D CNN与LSTM架构在股票收益预测中的增量经济价值 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - \hat{y}_i)^2` | 引入1D CNN和LSTM模型能够从蜡烛图、交易量和技术指标中提取更丰富的信息，从而提高预测股票收益的准确性。 |
| 2 | 2D CNN图像表示与特征构建 | A股 / 股票 | `\text{Image}(t, x, c) = \begin{cases}   \text{OHLC}(t, x) & \text{if } c = 0 \   \text{Volume}(t, x) & \text{i` | 通过将OHLC价格、交易量和技术指标转化为九通道灰度图像，可以有效捕捉市场动态的结构性信息，从而提升技术指标在股票预测中的经济价值。 |
| 3 | AI赋能下的商品量化择时因子回测检验框架 | 商品期货 / CTA | `\text{Sharpe} = \frac{\text{年化收益}}{\text{最大回撤}}` | 通过批量回测与参数筛选，可以有效验证商品量化择时因子的有效性，确保模型在不同市场条件下的稳健性。 |
| 4 | AI驱动的因子挖掘与预测建模 | 商品期货 / CTA | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - \hat{y}_i)^2 + \lambda \\|\theta\\|_2^2` | 深度学习模型能够通过自动学习高维特征交互和非线性关系，挖掘出传统线性模型难以捕捉的有效因子，从而提高因子预测的准确性和稳定性。 |
| 5 | AI高频代码生成与滚动验证 | 通用 / 跨资产 | `F_t = f_{\theta}(X_t),\quad \theta_t = \operatorname*{arg\,min}_{\theta} L_{train,t}` | 让模型生成高频因子代码，并在滚动窗口训练验证后筛选。 |
| 6 | CMEM乘法成交量因子 | A股 / 股票 / 商品期货 / CTA | `V_{t,j}=\eta_t\,s_{t,j}\,\mu_{t,j}\,\epsilon_{t,j}` | CMEM decomposes volume into daily, periodic, non-periodic components and iid error. |
| 7 | DeepScalper: 风险感知强化学习框架 | 通用 / 跨资产 | `\min_{\theta_q} \mathcal{L}_q(\theta_q) = \mathbb{E}_{(s,a,r,s') \sim D} \left[ \frac{1}{N} \sum_{d \in \{p,q\` | 通过引入风险感知辅助任务和精细的二维动作空间，DeepScalper能够提高日内交易策略的长期收益和风险控制能力。 |
| 8 | ETF 申赎非基本面冲击的VAR因果检验 | A股 / 股票 / ETF / 基金 | `\min_{\mathbf{w}} \sum_{k=0}^{W-1} w_k \text{imp}_{i,t-k} \text{ s.t. } \sum_{k=0}^{W-1} w_k = W` | 引入VAR模型与Granger因果检验，能够准确捕捉ETF申赎冲击对个股价格的影响，构建的ERFS因子能够有效衡量个股承受的ETF净申赎压力。 |
| 9 | ETF流动性压力滚动监测方法 | ETF / 基金 | `L_t=\alpha\frac{Spread_t}{Mid_t}+\beta\frac{Vol_t}{AUM_t+\epsilon}` | ETF流动性压力滚动监测方法能够将来源文档中的压力指数、价差、中间价信息转化为可回测信号。 |
| 10 | ETF高频资金流成分聚合方法 | ETF / 基金 | `F_{ETF,t}=\sum_{k=1}^{K}\omega_{k,t}F_{k,t}` | ETF高频资金流成分聚合方法能够将来源文档中的ETF资金流、成分权重、个股流量信息转化为可回测信号。 |
| 11 | GRU 模型在港股中的应用 | A股 / 股票 / 港股 / 港股通 | `L = -\text{IC}(y, \hat{y}) \quad \text{其中} \quad \text{IC}(y, \hat{y}) = \frac{\text{Cov}(y, \hat{y})}{\sqrt{\` | GRU 模型通过双门控结构，能够有效捕捉量价、基本面数据的动态时序规律，相比传统线性因子模型，能够提高因子挖掘的准确性。 |
| 12 | GRU因子 | A股 / 股票 / 港股 / 港股通 | `\text{GRU}(\mathbf{x}_t) = \text{GRU}_{\text{layer1}}(\mathbf{x}_t) \rightarrow \text{GRU}_{\text{layer2}}(\te` | 当GRU因子值较高时，预期标的在月频周期内呈正收益特征。 |
| 13 | HAR-D波动率预测因子 | A股 / 股票 / 商品期货 / CTA | `\widehat{RV}_{t+h}=\beta_0+\beta_dRV_t^{(d)}+\beta_wRV_t^{(w)}+\beta_mRV_t^{(m)}+\beta_DD_{\tau_{t+h}}` | Intraday HAR extends heterogeneous autoregression with diurnal and intraday terms. |
| 14 | Kronos时序基础模型的预训练与微调框架 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - \hat{y}_i)^2` | 通过预训练和微调的两阶段框架，Kronos模型能够深度挖掘金融市场数据特征，提高模型在金融预测任务中的表现。 |
| 15 | OLS日内成交量预测方法 | A股 / 股票 / 商品期货 / CTA | `\widehat V_{i,t+h}=\hat\alpha_i+u_{i,t}^\top\hat\beta_i` | OLS predicts future intraday volume from HF predictors. |
| 16 | XGBoost成交量预测方法 | A股 / 股票 / 商品期货 / CTA | `\hat f=\arg\min_{f\in\mathcal F}\sum_i\ell(V_{i,f}(u_i))+\sum_k\Omega(f_k)` | XGBoost minimizes prediction loss plus tree regularization. |
| 17 | 信息理论度量的金融市场序列模型 | A股 / 股票 | `Hm = -\sum_{w \in A^m} p(w) \log_2 p(w)` | 引入信息理论度量可以稳定优于传统基线方法，通过比较不同序列的熵值，可以识别出哪些序列具有较高的信息效率。 |
| 18 | 全频段量价因子合成 | A股 / 股票 | `全频段量价因子 = \text{高频量价分支} + \text{低频量价分支} \\ 高频增强全频段量价因子 = \text{全频段量价因子} + \text{可学习50头等权因子}` | 神经网络挖掘高频因子相比人工构造因子具有更高的RankIC和多头超额收益 |
| 19 | 共同冲击多元Hawkes过程方法 | 通用 / 跨资产 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{n} \left( \sum_{k} \sum_{j} Q_{kj} \int_{0}^{t} \mu_{0,j}(s) \mu_{Lk` | 引入延迟共同冲击模型可以更准确地捕捉高频交易市场的事件数据依赖性，从而提高模型的预测精度。 |
| 20 | 分钟收益加权跳跃因子 | A股 / 股票 / 商品期货 / CTA | `J^{ret240}_{i,t}=\sum_{m=1}^{240}w_m\log(C_{i,t,m}/C_{i,t,m-1})` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验分钟收益加权跳跃因子对后续收益、波动或流动性状态的解释能力。 |
| 21 | 分钟资金流切割与市场中性残差方法 | A股 / 股票 / 商品期货 / CTA | `F_t^{\perp}=F_t-\hat\beta_tR_t^{\mathrm{mkt}}` | 对微观成交、盘口或技术状态进行结构化编码，可以提高短周期预测信号的可复现性。 |
| 22 | 分钟资金流订单分层与强度指标构建方法 | A股 / 股票 / 商品期货 / CTA | `F_t^{(c)}=\frac{B_t^{(c)}-S_t^{(c)}}{B_t^{(c)}+S_t^{(c)}+\varepsilon}` | 对微观成交、盘口或技术状态进行结构化编码，可以提高短周期预测信号的可复现性。 |
| 23 | 吸收率指标的离散化状态信号 | A股 / 股票 | `DAR_t = \frac{AR_t^{short} - AR_t^{base}}{\sigma_t} Long\ DAR_t = \frac{AR_t^{short} - AR_t^{base_{250}}}{\sig` | 通过将吸收率指标转化为离散状态信号，可以更有效地识别市场系统性风险的变化，特别是在极端回撤预警和行业配置应用中。 |
| 24 | 因子收益清洗与特征选择 | A股 / 股票 / 商品期货 / CTA | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i} (y_i - \hat{y}_i)^2` | 通过特征选择和清洗提高因子的预测能力，特别关注时序特征的平稳性与收益率序列的稳定性。 |
| 25 | 固定Value+GRUWeight挖掘因子 | A股 / 股票 | `L_t = L_{agg,t} + A_{head}L_{head,t} + A_{decorr}L_{decorr,t}\\ L_{agg,t} = -\text{Corr}(Fit, Y_t)\\ L_{head,t` | 当固定Value模块和GRUWeight模块结合时，预期因子在日频数据上呈正向收益特征。 |
| 26 | 固定Value+TransformerWeight挖掘因子 | A股 / 股票 | `\text{因子} = \sum_{i=1}^{240} \text{Value}(i) \times \text{TransformerWeight}(i)` | 当固定Value模块和TransformerWeight模块结合时，预期标的在日频周期呈正向收益特征。 |
| 27 | 均值场内幕交易Kalman-Bucy滤波估计框架 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \min_{\theta} \left( \sum_{i=1}^{N} (P_i - U_i)^2 + c \sum_{i=1}^{N} (U_i ` | 通过Kalman-Bucy滤波技术估计基本面价值和价格动态，能够有效地筛选出与价格相关的特征，并在有限玩家游戏中实现近似纳什均衡。 |
| 28 | 基于CNN+GRU的筹码分层结构端到端建模 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - f(x_i; \theta))^2` | 通过端到端建模，能够从高维、非线性的筹码特征中挖掘潜在的Alpha信号，相比传统量价指标，能够更好地捕捉市场参与者在不同成本区间上的存量持仓结构。 |
| 29 | 基于GRU的K线技术分析专家模型 | A股 / 股票 | `-\text{IC}(\mathbf{y}, \mathbf{\hat{y}}) = -\frac{\sum_{i=1}^{n} (y_i - \bar{y})(\hat{y}_i - \bar{\hat{y}})}{\` | 通过引入GRU神经网络，模型能够自动学习并提取K线序列中的高阶形态特征，实现截面选股与时序择时的双重能力。相较于传统技术指标的线性组合，GRU模型的非线性变换能力使其表征能力远超… |
| 30 | 基于吸收率的系统性风险识别框架 | A股 / 股票 | `K 是用于计算的特征向量数量。N 是资产总数。\sigma_Ei^2 是第 i 个特征向量的方差。\sigma_Aj^2 是第 j 个资产的方差。` | 通过主成分分析（PCA）识别行业与风格层面的风险共振，能够有效刻画市场脆弱性，相比传统线性模型或基线权重，能够提供更有效的风险识别与择时策略。 |
| 31 | 基于回归排序的DINO模型优化 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} \sum_{j \in \mathcal{N}_K(i, t)} e^{-\lambda s_{j, \tau}} (` | 通过回归排序调整预训练的DINO模型，使得具有相似后续收益的图表成为更接近的邻居，从而提高预测的准确性。 |
| 32 | 基于场论的隐含波动率表面模型 | A股 / 股票 / 股指期货 / 期权 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i,j} (\sigma_{\theta_{i,x,j}}(t) - \sigma_{\theta_{i,x,j}}(t-\Delta ` | 该模型的核心假设是，通过场论模型描述期权隐含波动率的协方差，能够更准确地捕捉期权隐含波动率的协方差结构。 |
| 33 | 基于多层级智能体的商品期货因子挖掘与组合优化 | 商品期货 / CTA | `\text{综合得分} = \frac{1}{4} (IC + \text{Rank IC} + ICIR + \text{Rank ICIR})` | 通过多层级智能体生成因子代码，并结合多角色审查修复与时序截断检验来控制代码质量，提高因子库的整体表现。 |
| 34 | 基于成交量的动量因子改造方法 | A股 / 股票 | `\text{日内因子} = \text{P5} - \text{P1}, \quad \text{隔夜因子} = \text{P1} - \text{P5}` | 引入成交量信息可以增强动量因子的预测能力，特别是在高换手率的情况下，因子的反转信号会更加强烈。 |
| 35 | 基于日内收益曲线的半参数条件VaR和ES预测 | A股 / 股票 / ETF / 基金 | `Y_t = m(X_t) + \sigma(X_t) \varepsilon_t` | 引入局部线性估计方法可以有效捕捉日内收益曲线的非线性关系，提高极端风险预测的准确性。 |
| 36 | 基于时序特征的因子挖掘框架 | A股 / 股票 / 商品期货 / CTA | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - \hat{y}_i(\theta))^2` | 引入机器学习模型能够自动挖掘因子特征，相比传统线性模型或手动特征工程，能够更好地捕捉复杂的市场动态。 |
| 37 | 基于时点动量的热点概念选股策略 | A股 / 股票 | `\mathcal{L}(\mathbf{w}) = \sum_{i=1}^{N} w_i \cdot \text{Rank}(M_i) \cdot 2^{-\frac{n_i}{H}}` | 引入时间衰减加权融合不同类型的时点动量因子，能够稳定优于传统线性模型或基线权重。 |
| 38 | 基于机构观点的一致预期因子构造逻辑 | 商品期货 / CTA | `\text{net\_sentiment} = \text{bull\_ratio} - \text{bear\_ratio}` | 通过不同聚合视角和数学变换，从原始评级数据中提取出机构群体在不同信息维度上的状态，能够稳定优于传统基线方法。 |
| 39 | 基于滚动阈值的Zscore框架 | 商品期货 / CTA / 债券 / 利率 | `\text{Zscore} = \frac{x - \mu}{\sigma}` | 通过滚动阈值的Zscore框架构建多周期的综合压力指数，能够有效识别流动性风险的异常突变点，从而提前预警流动性风险，规避资产普跌时期。 |
| 40 | 基于衍生品指标的宽基指数择时框架 | A股 / 股票 / 股指期货 / 期权 | `z_t = \frac{1}{126} \sum_{i=t-126}^{t-1} \mathbb{I}(x_i \leq x_t) \times 100` | 通过引入衍生品指标，该框架能够提供更具前瞻性和解释力的择时信号，相比传统基于现货价格的择时方法，能够更有效地捕捉市场风险与机会窗口。 |
| 41 | 基于高频交易数据的随机森林模型 | 通用 / 跨资产 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{n} \left( y_i - \hat{y}_i(\theta) \right)^2` | 引入随机森林模型可以有效挖掘高频交易数据中的微结构变量，从而提高预测市场指标的准确性。 |
| 42 | 多因子MLP模型的市场状态重塑 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - \hat{y}_i)^2 + \lambda \\|\theta\\|_2^2` | 引入四指数状态能够通过非线性映射，使得多因子MLP模型更好地适应不同市场状态下的变化，提高预测精度。 |
| 43 | 多因子回归分析下的季节性因子挖掘 | A股 / 股票 / 债券 / 利率 | `R(t)_{Season} = \alpha + \beta_{Carry} \cdot R(t)_{Carry} + \beta_{Momentum} \cdot R(t)_{Momentum} + \beta_{Sk` | 引入多因子回归分析可以挖掘出具有预测能力的季节性因子，通过等权重组合多个季节性因子可以实现较高的净收益和与现有时间序列因子低相关性的回报。 |
| 44 | 多因子策略模型构建 | 商品期货 / CTA | `\rho_{ij} = \frac{\sum_{t=1}^{T}(x_{it} - \bar{x}_i)(y_{jt} - \bar{y}_j)}{\sqrt{\sum_{t=1}^{T}(x_{it} - \bar{x` | 引入多维度相关性因子能够稳定优于传统线性模型，提高策略的预测精度和稳定性。 |
| 45 | 多维打分模型的分层与不分层对比 | A股 / 股票 | `\text{Score} = \frac{1}{N} \sum_{i=1}^{N} \text{signal}_i` | 通过直接对子维度等权均值合成，可以提高模型在极端行情下的表现，避免传统多维择时体系在极端行情下表现不佳的问题。 |
| 46 | 多维打分模型的路径优选合成 | A股 / 股票 | `\text{Score} = \sum_{i=1}^{12} \text{Weight}_i \cdot \text{Signal}_i` | 通过路径优选机制，限制指标仅在其擅长场景发挥作用，可以显著提升模型在拐点和趋势识别上的表现。 |
| 47 | 多维打分模型的降频后业绩表现 | A股 / 股票 | `\text{夏普比} = \frac{\text{平均收益} - \text{无风险利率}}{\text{标准差}}` | 通过降低调仓频率，可以优化多维打分模型的长期收益和稳定性，避免频繁交易带来的磨损。 |
| 48 | 大模型生成交易规则与选股组合构造 | A股 / 股票 | `第一步：生成交易规则集合 R = \{r_1, r_2, \ldots, r_n\}，其中每个交易规则 r_i 通过大语言模型生成，并按卡玛比率 K_i 筛选，取 K_i 前若干名。第二步：统计股票池内股票的得票数，选取` | 引入大语言模型生成交易规则，并按卡玛比率筛选规则集，可以提高选股组合的均衡性和有效性。 |
| 49 | 季节性因子集成构建方法（Seasonality Ensemble） | A股 / 股票 / 债券 / 利率 | `\text{R}(t)_{\text{Season}} = \alpha + \beta_{\text{Carry}} \cdot \text{R}(t)_{\text{Carry}} + \beta_{\text{Mo` | 通过组合多个季节性因子，可以提高投资组合的收益风险比，因为综合季节性因子在不同资产类别中的表现优于单独的季节性因子。 |
| 50 | 季节性特征Nadaraya-Watson核回归方法 | A股 / 股票 / 商品期货 / CTA | `\hat{s}(t) = \frac{\sum_{j=1}^{T} \kappa_b(x_k(j) - x_k(t)) s_k(j)}{\sum_{j=1}^{T} \kappa_b(x_k(j) - x_k(t))}` | 引入 Nadaraya-Watson 核回归模型可以更准确地估计季节性特征的响应函数，从而提高因子挖掘和组合构建的精度。 |
| 51 | 实体比例跳跃方向因子 | A股 / 股票 / 商品期货 / CTA | `J^{body}_{i,t}=\frac{\|C_{i,t}-O_{i,t}\|}{H_{i,t}-L_{i,t}+\epsilon}\operatorname{sgn}(C_{i,t}-O_{i,t})` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验实体比例跳跃方向因子对后续收益、波动或流动性状态的解释能力。 |
| 52 | 实时盯盘的量化模型 | 债券 / 利率 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - f(x_i; \theta))^2` | 引入实时盯盘的量化模型能够通过自动化交易系统，消除人工交易中的错误风险，提高交易效率。 |
| 53 | 微观结构与量价研究指标（Quarter-hour opening order imbalance methodolog… | 通用 / 跨资产 | `OF_t=\sum_{k\in t}V_kD_k,\qquad OI_t=\frac{OF_t}{\sum_{k\in t}V_k}\in[-1,1]` | 微观结构与量价研究指标（Quarter-hour opening order imbalance methodology）通过公式刻画The Quarter-Hour Effec… |
| 54 | 批量回测与参数筛选 | 商品期货 / CTA | `\text{Net Sharpe} = \frac{\text{Mean Return}}{\text{Standard Deviation}}` | 通过批量回测筛选出最优因子参数，可以提高量化择时模型的性能。 |
| 55 | 技术择时价量指标滚动集成方法 | A股 / 股票 / 商品期货 / CTA | `S_t=\sum_{k=1}^{K}\omega_k z_{k,t}` | 对微观成交、盘口或技术状态进行结构化编码，可以提高短周期预测信号的可复现性。 |
| 56 | 换月跳空对齐与预测评估方法（Roll-Jump） | 商品期货 / CTA | `E[Ut,q \| Ft] = 0, \Delta \text{price}(\hat{y}_{t,q}) = -E[\hat{y}_{t,q}^2] + 2E[\hat{y}_{t,q}R_{t,q}] - E[R_{` | 引入滚动跳跃对预测误差的影响，修正预测基准，使得模型预测误差更准确，从而提高模型预测的准确性。 |
| 57 | 收盘位置跳跃过滤因子 | A股 / 股票 / 商品期货 / CTA | `J^{pos}_{i,t}=\frac{C_{i,t}-L_{i,t}}{H_{i,t}-L_{i,t}+\epsilon}\,\mathbf{1}_{jump}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验收盘位置跳跃过滤因子对后续收益、波动或流动性状态的解释能力。 |
| 58 | 日内交易增强策略下的风险平价组合优化 | A股 / 股票 / 商品期货 / CTA | `R_{\text{enhanced}} = \sum_{i=1}^{n} w_i \cdot R_i \quad \text{subject to} \quad \sum_{i=1}^{n} w_i = 1 \quad ` | 通过日内交易增强策略改善股票和商品ETF的风险收益特征，可以提升风险平价组合的表现。 |
| 59 | 日内开盘动量信号交易统计 | A股 / 股票 / 商品期货 / CTA | `R_{\text{enhanced}} = \begin{cases} R_{\text{open}} + R_{\text{close}} & \text{if } R_{\text{open}} > 0 \\ \ma` | 通过日内开盘动量效应设计增强交易方案，结合隔夜收益方向过滤信号，可以有效提升ETF配置组合的收益表现。 |
| 60 | 日内走前扩展窗口验证方法 | 通用 / 跨资产 | `\hat\theta_t=\arg\min_{\theta}L_{1:t-1}(\theta)_{m3}` | 统一的数据处理与验证流程能够把论文中的高频机制稳定转化为可复现实验接口。 |
| 61 | 日内跳跃多指标机器学习预测流程 | A股 / 股票 / 商品期货 / CTA | `\hat y_{t+1}=f(J_t+L_t+T_t;\theta)` | 该方法论从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验日内跳跃多指标机器学习预测流程对后续收益、波动或流动性状态的解释能力。 |
| 62 | 最优交易速度的数学建模 | 通用 / 跨资产 | `\min_{\nu_t} J_I(\nu; \delta, \kappa) = \mathbb{E} \left[ \int_0^T \left( -\tilde{\delta}_t + \kappa \nu_t + \` | 引入最优交易速度的数学建模方法，通过求解前向后向随机微分方程（FBSDE），可以更精确地捕捉交易速度的动态变化，相比传统线性模型或基线权重，该模型能更精确地捕捉交易速度的动态变化。 |
| 63 | 条件归一化流发射因子 | A股 / 股票 / 商品期货 / CTA | `x_t=f_{\theta,z_t}(u_t),\quad \log p(x_t\mid z_{t,c,t})=\log p(u_t)-\log\|\det J_f\|` | Conditional flow emissions model non-Gaussian observations. |
| 64 | 波动率成交量跳空联合分类方法 | 通用 / 跨资产 | `z_t=\mathbf{1}(R_t>q_R)\mathbf{1}(G_t>q_G)\mathbf{1}(V_t>q_V)_{m4}` | 统一的数据处理与验证流程能够把论文中的高频机制稳定转化为可复现实验接口。 |
| 65 | 波动率自适应HMM转移方法 | A股 / 股票 / 商品期货 / CTA | `p(z_t=j\mid z_{t-1}=i,c_t)=\operatorname{softmax}_j(W_{ij}c_t+b_{ij})` | 波动率自适应HMM转移方法通过公式刻画Neural Hidden Markov Model with Adaptive Granularity Attention for Hig… |
| 66 | 深度学习赋能因子挖掘框架 | A股 / 股票 | `公式原文中并未直接给出单一的数学公式，而是描述了模型构建与训练的流程。因此，无法直接形式化为单一的数学公式。但是，可以给出模型训练过程中的关键指标计算公式，例如RankIC的计算公式如下： \text{RankIC} =` | 通过引入TCN、XGBoost、GP遗传算法、jumpvar跳跃分解、spectral频域特征、basisfp基函数特征以及HiMAE、PhaseFormer、FSQ、PLanT… |
| 67 | 状态回归框架下的特征筛选与因子合成 | A股 / 股票 | `y_t = \alpha + \beta X_t + \epsilon_t \\ \text{其中} \\ \epsilon_t = y_t - (\alpha + \beta X_t) \\ \text{反转因子} =` | 引入状态回归框架可以稳定优于传统因子，通过回归估计指标在给定价格状态下的通常水平，并从实际值与拟合值的偏离中提取相对优势，以提高因子的选股能力。 |
| 68 | 状态回归模型改进量价因子 | A股 / 股票 / 债券 / 利率 | `\tilde{R}_{20,i,t} = \alpha_t + \beta_t \tilde{E}_{20,i,t} + \epsilon_{i,t}` | 状态回归模型通过回归残差衡量收益相对其路径水平的偏离，能够有效提高因子的选股能力。 |
| 69 | 神经网络波动率预测方法 | A股 / 股票 / 商品期货 / CTA | `\mathbf{h}_t=\phi(W_1\mathbf{u}_t+\mathbf{b}_1),\quad \hat y_t=W_2\mathbf{h}_t+b_2` | Neural networks model nonlinear interactions in volatility forecasting. |
| 70 | 端到端因子的指数增强组合优化 | A股 / 股票 | `\min_{\mathbf{w}} \mathbf{w}^\top \Sigma \mathbf{w} \text{ s.t. } \mathbf{w}^\top \mathbf{1} = 1, \mathbf{w}^\` | 通过结合端到端因子与PureAlpha因子，优化选股能力，提高指数增强组合的表现。通过控制市值和行业暴露，确保因子在不同市场环境下保持稳定选股能力，同时提高组合的超额收益和信息比… |
| 71 | 筹码龄分层端到端因子 | A股 / 股票 | `A_t(a,p) = \begin{cases} D_t(p) & \text{若 } a = 1 \\ A_{t-1}(a-1,p) & \text{若 } a > 1 \end{cases}` | 不同持有周期的筹码在成本分布上的差异能够反映市场参与者在不同成本区间上的存量持仓结构，进而影响短期供需变化、交易摩擦和市场博弈状态。 |
| 72 | 维度匹配因子挖掘方法论 | A股 / 股票 | `\text{IC} = \frac{\sum_{i=1}^{N} (r_i - \bar{r}) (f_i - \bar{f})}{\sqrt{\sum_{i=1}^{N} (r_i - \bar{r})^2 \sum_` | 通过残差波动率算子聚合每笔成交额和成交量占比，可以挖掘出更有效的因子，提高因子的IC和超额收益。 |
| 73 | 综合资金流视角的选股策略 | A股 / 股票 | `EtfNetCreationPressure = \frac{\sum_{i=1}^{n} (ETF_{i}^{买入} - ETF_{i}^{卖出}) \cdot Weight_{i}}{MarketCap_{i}}` | 通过标准化处理提高资金流指标的选股能力，特别是通过ETF净申赎压力因子、高频订单资金流、融资融券资金流及外资资金流等多维度资金流指标的综合运用，以增强因子的选股效果。 |
| 74 | 行业高频资金流横截面排序方法 | 通用 / 跨资产 | `S_{j,t}=\frac{Rank(F_{j,t})-1}{N_t-1}` | 行业高频资金流横截面排序方法能够将来源文档中的行业得分、资金流排名、行业数信息转化为可回测信号。 |
| 75 | 路径合并技术：消除回测路径依赖偏差 | A股 / 股票 | `R_t = \frac{1}{N} \sum_{i=1}^{N} \left( \frac{V_t^{(i)}}{V_0^{(i)}} \right)^{\frac{1}{T}} - 1` | 路径合并技术通过归一化处理不同调仓起点的净值曲线并计算每日收益率的算术平均值，消除了路径依赖偏差，确保策略表现的稳健性。 |
| 76 | 连续时间线性均衡模型构建 | 通用 / 跨资产 | `pt = \bar{v}_t + \frac{1}{\gamma_\Sigma(t)} dwt` | 通过直接使用随机工具构建连续时间线性均衡模型，可以克服在不完全竞争条件下价格过程定义的难题，从而构建出数学上合理的问题模型。 |
| 77 | 量价指纹模型的构建与应用 | A股 / 股票 | `f: \mathbb{R}^{T \times D} \rightarrow \mathbb{R}^{d}, \quad e = f(x), \quad x \in \mathbb{R}^{T \times D}, \q` | 量价指纹模型通过因果Transformer架构与双任务自监督学习，理解市场动态背后的因果机制与结构关系，提取日内量价行为中蕴含的特征。 |
| 78 | 量价指纹模型的迭代：行为选股与条件风格收益的协同建模 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \mathcal{L}_{T1} + 0.3\mathcal{L}_{cons} + 0.01\mathcal{L}_{ortho}` | 通过多任务梯度和房间正交约束，优化指纹空间的结构化信息，提高模型的预测能力。 |
| 79 | 量价深度学习因子多频融合方法 | A股 / 股票 / 商品期货 / CTA | `\hat r_{t+1}=\sum_{f\in\mathcal{F}}\omega_f\,g_f(X_t)` | 对微观成交、盘口或技术状态进行结构化编码，可以提高短周期预测信号的可复现性。 |
| 80 | 隐藏层FiLM调制多因子MLP | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - \hat{y}_i)^2 + \lambda \\|\theta\\|_2^2` | 通过FiLM机制调节隐藏层表示，使模型在不同市场环境下调整股票特征的表示，从而提高因子轮动的灵活性和适应性。 |
| 81 | 难做指数 | A股 / 股票 | `HHI + \text{头部占比} + \text{离散度} = \text{难做指数} \\ \text{难做指数} = \frac{HHI + \text{头部占比} + \text{离散度}}{3} \\ \tex` | 在高市场状态指标（如高成交额集中度、高正收益贡献头部占比）的市场环境下，因子的有效性较低；而在低市场状态指标的环境下，因子的有效性较高。 |
| 82 | 高频交易数据的PCA与DBSCAN聚类分析 | A股 / 股票 | `\mathbf{Y} = \mathbf{P} - \mathbf{P}_t, \quad \mathbf{P}_t = \frac{1}{l} \sum_{i=1}^{l} (\mathbf{P}_{ti} - \ma` | 通过PCA和DBSCAN技术，可以有效提取高频交易数据中的关键特征，识别不同市值股票的交易行为模式。 |
| 83 | 高频特征参数化：分钟级可解释因子挖掘框架 | A股 / 股票 | `Euc_Dist(A, B)` | 通过引入高频交易数据中的分钟级信号，可以有效提升指数增强策略的表现，尤其是在中小市值股票中捕捉风格收益。 |
| 84 | 高频状态识别与风险平价切换方法 | A股 / 股票 / 商品期货 / CTA | `\omega_t=\operatorname{RP}(\Sigma_t\mid S_t)` | 对微观成交、盘口或技术状态进行结构化编码，可以提高短周期预测信号的可复现性。 |
| 85 | 高频资金流因子择时策略构建 | A股 / 股票 | `\text{策略收益} = \begin{cases} \text{行业指数收益} & \text{因子值} \geq 1 \\ \text{空仓} & \text{因子值} \leq 0 \\ \text{维持上期仓位` | 高频资金流因子能够有效捕捉行业中的买卖信号，通过双阈值规则，实现稳健或激进的多头策略，从而获得超额收益。 |
| 86 | 高频量价因子低频化处理 | 港股 / 港股通 | `z_{i,t}^{(k)} = \frac{f_{i,t}^{(k)} - \mu_t^{(k)}}{\sigma_t^{(k)}}, \quad \tilde{f}_{i,t}^{(k)} = \frac{1}{W}\` | 高频量价因子的低频化处理结合GRU时序模型能够稳定优于传统线性模型或基线权重，提升港股通选股效果。 |

## 小时频 (1h~4h)（8 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | K线行情与研究观点对齐方法 | 通用 / 跨资产 | `C_t=K_t+V_t+\delta_t` | K线行情与研究观点对齐方法能够将来源文档中的对齐结论、K线序列、历史观点信息转化为可回测信号。 |
| 2 | 事件前后冲击响应估计方法 | 通用 / 跨资产 | `IRF(k)=\mathbb{E}[r_{t+k}-r_t\mid e_t=1]_{m10}` | 统一的数据处理与验证流程能够把论文中的高频机制稳定转化为可复现实验接口。 |
| 3 | 小时比特币预测决策层流程 | A股 / 股票 / 商品期货 / CTA | `\pi_t=\operatorname{clip}(\hat r_t,[-1,1])\mathbf{1}\{\|\hat r_t\|>c_t\}` | 该方法论从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验小时比特币预测决策层流程对后续收益、波动或流动性状态的解释能力。 |
| 4 | 日内期货序列LSTM与梯度提升对比框架 | 商品期货 / CTA | `\min_{\theta} \mathcal{L}(\theta) = -\sum_{i=1}^{N} \left[y_i \log(h_\theta(x_i)) + (1-y_i) \log(1-h_\theta(x_` | 引入LSTM模型可以更好地捕捉序列信息，从而在预测未来60分钟内价格方向上优于梯度提升模型。 |
| 5 | 未平仓量成交量一致性审计流程 | A股 / 股票 / 商品期货 / CTA | `Q_t=\frac{\|\Delta OI_t\|-\|V_t-2\|}{\|V_t\|+\epsilon}` | 该方法论从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验未平仓量成交量一致性审计流程对后续收益、波动或流动性状态的解释能力。 |
| 6 | 永续合约资金费率基差套利流程 | A股 / 股票 / 商品期货 / CTA | `\pi_t=\operatorname{sgn}\left(FR_t-\operatorname{ann}(P^{perp}_t/P^{spot}_t-1)\right)` | 该方法论从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验永续合约资金费率基差套利流程对后续收益、波动或流动性状态的解释能力。 |
| 7 | 贝叶斯图模型CTA分解方法 | 商品期货 / CTA | `r_t=β_t·r_{m,t}+f_{ST,t}·β_{ST,t}+f_{LT,t}·β_{LT,t}+ε_t` | Create horizon-specific lookback-straddle factors, specify latent time-varying exposures… |
| 8 | 高频小波多尺度信号流程 | A股 / 股票 / 商品期货 / CTA | `r_t=A_{J,t}+\sum_{j=1}^{J}D_{j,t}` | 该方法论从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验高频小波多尺度信号流程对后续收益、波动或流动性状态的解释能力。 |

## 日频 (Daily)（64 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 151策略：三均线构造 | 通用 / 跨资产 | `\mathrm{Signal}_t=\begin{cases}1,&\mathrm{MA}_{T_1}>\mathrm{MA}_{T_2}>\mathrm{MA}_{T_3}\\-1,&\mathrm{MA}_{T_1}` | 151策略：三均线构造通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 2 | 151策略：单均线构造 | 通用 / 跨资产 | `\mathrm{SMA}_T(t)=\frac{1}{T}\sum_{k=0}^{T-1}P_{t-k},\\\mathrm{EMA}_T(t)=\frac{\sum_{k=1}^{T}\lambda^{k-1}P_{t` | 151策略：单均线构造通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 3 | 151策略：双均线交叉构造 | 通用 / 跨资产 | `\mathrm{Signal}_t=\begin{cases}1,&\mathrm{MA}_{T\prime}(t)>\mathrm{MA}_T(t)\\-1,&\mathrm{MA}_{T\prime}(t)<\mat` | 151策略：双均线交叉构造通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 4 | 151策略：期权组合到期支付分解方法 | 股指期货 / 期权 | `\Pi_t=\sum_{j=1}^{J}n_j\,\max(\eta_j(S_t-K_j),0)-D` | 系统化拆解跨式、宽跨式、价差和蝶式期权的到期支付，将每一腿的方向、执行价和净借记统一到可复核的组合表达。 |
| 5 | 151策略：统计套利均值方差优化方法 | 通用 / 跨资产 | `\max_w\;w^\top E-\lambda w^\top Cw\quad\mathrm{s.t.}\quad\mathbf1^\top w=0` | 以预期收益减协方差风险为目标，并加入权重和约束求解美元中性统计套利组合，适合将多个反转或残差信号统一执行。 |
| 6 | 151策略：通道突破构造 | 通用 / 跨资产 | `B_{\mathrm{top}}=\max_{1\le k\le T}P_{t-k},\\B_{\mathrm{bottom}}=\min_{1\le k\le T}P_{t-k}` | 151策略：通道突破构造通过公式刻画151 Trading Strategies中的可观测市场现象，并用于检验其对未来收益或风险的解释能力。 |
| 7 | AI因子生成优化融合流程 | 通用 / 跨资产 | `F_{final}=Fuse(Optimize(Generate(Data)))` | 用提示工程生成候选因子，迭代优化后与传统因子融合。 |
| 8 | AI智能体在商品期货因子挖掘中的因子去重与风险调整 | 商品期货 / CTA | `\text{相关性去重约束} = \text{若} \rho_{ij} > 0.95 \text{则} \text{剔除} i \text{或} j` | 通过引入期货特色数据、风险调整预测目标和去重约束，可以有效提高因子库的稳定性和有效性。 |
| 9 | Alpha158与Alpha360去冗余构建流程 | A股 / 股票 / 商品期货 / CTA | `Z_t=\operatorname{PCA}\left(\operatorname{rank}(X^{158}_t\cup X^{360}_t)\right)` | 该方法论从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Alpha158与Alpha360去冗余构建流程对后续收益、波动或流动性状态的解… |
| 10 | Alpha360 开盘价滞后比因子（Q360） | A股 / 股票 / 商品期货 / CTA | `Q^{360,O}_{t}=\frac{O_{t-1}}{C_t+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Alpha360 开盘价滞后比因子（Q360）对后续收益、波动或流动性状态的解… |
| 11 | Alpha360 成交量滞后比因子（Q360） | A股 / 股票 / 商品期货 / CTA | `Q^{360,V}_{t}=\frac{V_{t-5}}{C_t+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Alpha360 成交量滞后比因子（Q360）对后续收益、波动或流动性状态的解… |
| 12 | Alpha360 收盘价滞后比因子（Q360） | A股 / 股票 / 商品期货 / CTA | `Q^{360,C}_{t}=\frac{C_{t-4}}{C_t+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Alpha360 收盘价滞后比因子（Q360）对后续收益、波动或流动性状态的解… |
| 13 | Alpha360 最低价滞后比因子（Q360） | A股 / 股票 / 商品期货 / CTA | `Q^{360,L}_{t}=\frac{L_{t-3}}{C_t+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Alpha360 最低价滞后比因子（Q360）对后续收益、波动或流动性状态的解… |
| 14 | Alpha360 最高价滞后比因子（Q360） | A股 / 股票 / 商品期货 / CTA | `Q^{360,H}_{t}=\frac{H_{t-2}}{C_t+\epsilon}` | 该技术指标从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验Alpha360 最高价滞后比因子（Q360）对后续收益、波动或流动性状态的解… |
| 15 | CTA因子研究框架 | 商品期货 / CTA | `Signal_t = Trend_t + Carry_t + Vol_t` | 以趋势、期限结构和波动率等因子构建CTA信号并评估。 |
| 16 | CTA市场状态-开仓-退出方法论 | 商品期货 / CTA | `Decision_t = Regime_t + Entry_t + Exit_t` | 先识别市场状态，再定义开仓和退出规则形成时序CTA流程。 |
| 17 | CTA时序与截面动量动态配置 | 商品期货 / CTA | `w_t=\operatorname*{arg\,max}_{w}\left\{w^\top s_t-\lambda\lVert w-w_{t-1}\rVert_2^2\right\}` | 依据时序和截面动量信号动态配置CTA品种权重。 |
| 18 | CTA趋势信号规则流程 | 商品期货 / CTA | `Position_t=\mathbf{1}(Break_t>0)-\mathbf{1}(Break_t<0)` | 按突破与均线规则生成方向仓位并设定退出条件。 |
| 19 | CogAlpha 智能体因子挖掘框架 | 商品期货 / CTA | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - f(x_i; \theta))^2` | 引入大模型生成因子代码，并结合遗传算法进行因子优化与筛选，能够有效提升因子的预测能力与稳定性。 |
| 20 | LLMRouter-GRU 情绪路由量价模型 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - \hat{y}_i)^2 + \lambda \sum_{j=1}^{M} \theta_j^2` | 通过引入大语言模型（LLM）对新闻舆情的情感分析能力，改进GRU量价模型，实现情绪分域建模，提升指数增强组合表现 |
| 21 | MACD参数自适应趋势策略流程 | A股 / 股票 / 商品期货 / CTA | `S_t=\operatorname{sgn}(MACD_t)\mathbf{1}\{ADX_t>25\}` | 该方法论从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验MACD参数自适应趋势策略流程对后续收益、波动或流动性状态的解释能力。 |
| 22 | TR信号滚动训练验证 | 通用 / 跨资产 | `\hat{s}=\operatorname*{arg\,max}_{s\in\mathcal{S}} Perf_{train}(s),\quad Perf_{valid}(\hat{s})` | 在滚动窗口内用前段训练、后段验证筛选技术信号。 |
| 23 | VIX波动率指数 | A股 / 股票 / 股指期货 / 期权 | `VIX_t = \sqrt{\frac{1}{30} \sum_{i=1}^{30} \left(\frac{P_t(i+1) - P_t(i)}{P_t(i)}\right)^2} \quad \text{其中} \q` | 当市场风险补偿发生变化时，VIX波动率指数能够帮助识别修复机会和防守压力。 |
| 24 | 中国国债主成分免疫组合方法 | 商品期货 / CTA / 债券 / 利率 | `\min_{w}\;w^{\top}\Sigma_f w\quad\mathrm{s.t.}\quad D_{PC}w=0,\;\mathbf1^{\top}w=1` | 以主成分久期暴露为约束最小化因子方差，构造水平、斜率和曲率中性且满足资金约束的免疫组合。 |
| 25 | 信用债生存曲线拟合方法 | 商品期货 / CTA / 债券 / 利率 | `\min_{\theta}\sum_{j=1}^{J}\omega_j\left(P^{mkt}_j-P^{model}_j(Q_{\theta})\right)^2` | 以债券市场价格与生存概率曲线模型价格的加权平方误差为目标拟合参数，输出可用于Carry、Rolldown和RV的信用曲线。 |
| 26 | 动态赫斯特状态切换流程 | A股 / 股票 / 商品期货 / CTA | `S_t=\begin{cases}trend,&H_t>0.5\\revert,&H_t<0.5\end{cases}` | 该方法论从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验动态赫斯特状态切换流程对后续收益、波动或流动性状态的解释能力。 |
| 27 | 卡尔曼无滞后趋势滤波流程 | A股 / 股票 / 商品期货 / CTA | `\hat x_{t\|t}=\hat x_{t\|t-1}+K_t(y_t-H\hat x_{t\|t-1})` | 该方法论从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验卡尔曼无滞后趋势滤波流程对后续收益、波动或流动性状态的解释能力。 |
| 28 | 可转债回测净值斜率因子 | 债券 / 利率 | `\frac{\sum_{j=0}^{19}(j-9.5)NAV_{83,t-j}}{\sum_{j=0}^{19}(j-9.5)^2+\epsilon_{83}}` | 可转债回测净值斜率因子能够将来源文档中的历史净值、窗口索引、平滑项信息转化为可回测信号。 |
| 29 | 可转债择时与仓位联动方法 | 债券 / 利率 | `w_t=\operatorname{clip}\left(w_0+\alpha z(Trend_t)-\beta z(Risk_t),0,1\right)` | 可转债择时与仓位联动方法能够将来源文档中的组合仓位、趋势分数、风险分数信息转化为可回测信号。 |
| 30 | 因子调整后的绩效评估 | A股 / 股票 | `\alpha = \mathbb{E}[R_t - \mathbb{E}[R_t\|F_t]]` | 引入因子调整后的绩效评估方法，可以有效检验模型的经济价值，对比不同特征组合下的模型表现，以确定最优特征组合。 |
| 31 | 国债期货CTD筛选与基差回测方法 | 股指期货 / 期权 / 债券 / 利率 | `j^*_t=\arg\min_{j\in\mathcal D}\left[P^{bond}_{j,t}-F^{fut}_tCF_{j,t}-AI_{j,t}\right]` | 对可交割券逐一计算现货价格减去期货转换后价值与应计利息的净基差，选择最小者作为CTD，再将CTD基差收益和切换成本纳入国债期货回测。 |
| 32 | 基于(μ, ρ, σ)的市场状态识别框架 | A股 / 股票 / 商品期货 / CTA | `TSI = \frac{\mu}{\sigma}` | 通过收益率序列的三元分解，识别长期趋势、短期惯性与背景噪声三个统计参数，并引入趋势信噪比指标来量化趋势的可交易性，以解决趋势追踪策略的盈亏同源困境。 |
| 33 | 基于GARCH的波动率预测模型 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{t=1}^{T} (r_t - \mu_t)^2 + \alpha (\sigma_t - \sigma_{t-1})^2 + \bet` | 引入GARCH模型能够捕捉波动率的动态变化，相比传统线性模型，能够更好地捕捉实际市场中的波动率特征。 |
| 34 | 基于GRU的指数技术形态预测模型 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} (y_i - \hat{y}_i)^2` | 引入GRU模型预测指数技术形态，通过连续预测值实现因子轮动与动态Alpha映射，能够稳定优于传统固定权重的因子合成方法。 |
| 35 | 基于历史视觉检索的股票收益预测特征筛选 | A股 / 股票 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{N} \left( y_i - \text{FT-DINO}(x_i; \theta) \right)^2` | 引入FT-DINO嵌入可以增强模型的预测能力，通过历史视觉检索增强的特征筛选方法能够稳定优于传统CNN。 |
| 36 | 基于市场状态划分的机器学习Alpha因子构建 | A股 / 股票 | `HHIt = \frac{\sum_{k} s_{k,t}^2 - \frac{1}{K_t}}{1 - \frac{1}{K_t}}` | 通过市场状态划分样本再训练模型，可以提高因子在不同市场环境下的有效性。 |
| 37 | 基于特征函数的VoV和Lev估计方法 | 通用 / 跨资产 | `\min_{\theta} \mathcal{L}(\theta) = \min_{\theta} \left( \sum_{i=1}^{n} (X_i - \mathbb{E}[X_i\|\theta])^2 + \l` | 通过特征函数构造VoV和Lev的估计器，并证明中心极限定理，以解决高频交易中VoV和Lev的估计问题。 |
| 38 | 基于规则的提示词工程与大模型技术分析 | 通用 / 跨资产 | `\text{ZG} = \min(g_1, g_2, g_3) \quad \text{ZD} = \max(d_1, d_2, d_3) \quad \text{背驰面积比值条件}` | 通过规则化提示词工程，实现多级别自动识别笔、线段、中枢的技术分析框架，能够稳定优于传统基于图像识别或纯数值输入的技术分析方法。 |
| 39 | 基于隔夜相关性的谱松弛聚类特征筛选 | A股 / 股票 | `\max_{\mathbf{X}} \text{NF}(\mathbf{X}) + \lambda \text{TF}(\mathbf{X})` | 通过谱松弛聚类算法，可以有效识别股票间的隔夜相关性特征，进而构建领先群组和滞后群组，实现更有效的投资组合构建 |
| 40 | 多信号单因子偏最小二乘择时 | 通用 / 跨资产 | `\hat y_{t+1}=\sum_{j=1}^{k}w_j s_{j,t}` | 用偏最小二乘聚合多个择时信号预测因子下期收益。 |
| 41 | 平台突破转折点与阻力位识别方法 | A股 / 股票 / 商品期货 / CTA | `\operatorname{Signal}_t=\mathbf{1}\{C_t>R_t\}\mathbf{1}\{\operatorname{turning}_t=1\}` | 对微观成交、盘口或技术状态进行结构化编码，可以提高短周期预测信号的可复现性。 |
| 42 | 微观结构与量价研究指标（GP changepoint LSTM methodology） | 通用 / 跨资产 | `k(x,xp)=k1 sigma+k2 barsigma` | 微观结构与量价研究指标（GP changepoint LSTM methodology）通过公式刻画Slow Momentum with Fast Reversion: A Tr… |
| 43 | 微观结构与量价研究指标（Graph-learned network momentum methodology） | 通用 / 跨资产 | `min_A tr(VT(D-A)V)-alpha log(A)+beta norm(A)^2; u_net=A_norm u` | 微观结构与量价研究指标（Graph-learned network momentum methodology）通过公式刻画Network Momentum across Asse… |
| 44 | 微观结构与量价研究指标（Momentum Transformer architecture methodology） | 通用 / 跨资产 | `Att=E[v], k=exp(dot/sqrt(d))` | 微观结构与量价研究指标（Momentum Transformer architecture methodology）通过公式刻画Trading with the Momentum… |
| 45 | 微观结构与量价研究指标（No-lag exponential moving average methodology） | 通用 / 跨资产 | `\operatorname{EMA}_{\alpha,wl}(x)=2\operatorname{EMA}_{\alpha}(x)-\operatorname{EMA}_{\alpha}^{2}(x)` | 微观结构与量价研究指标（No-lag exponential moving average methodology）通过公式刻画A bounded operator approa… |
| 46 | 技术形态专家模型统一框架 | 通用 / 跨资产 | `Score_t=\sum_{k=1}^{K}w_k Pattern_{k,t}` | 将技术形态规则作为专家得分，统一用于选股、择时和多资产轮动。 |
| 47 | 无套利修复风险验证方法 | 股指期货 / 期权 / 通用 / 跨资产 | `\mathcal R=\operatorname{SD}\!\left(\{G_m,\Delta_m,\nu_m\}_{m=1}^{M}\right)` | Method captures option-surface risk robustly. |
| 48 | 时序CTA策略中的ATR移动止损机制 | A股 / 股票 / 商品期货 / CTA | `k \cdot \text{ATR}(t) = \text{止损价位}(t) - \text{最高价}(t) \quad \text{或} \quad \text{止损价位}(t) = \text{最低价}(t) + k` | 引入ATR移动止损机制能够动态调整止损价位，提升策略的抗噪性和灵敏度，从而在趋势反转初期锁定大部分利润。 |
| 49 | 时序CTA策略中的信号融合体系 | A股 / 股票 / 商品期货 / CTA | `TSI = \frac{\mu}{\sigma}` | 通过多层级信号融合体系，提升时序CTA策略的信号可比性和适应性，解决传统动量策略的痛点。 |
| 50 | 期债短周期量价评分构建方法 | 债券 / 利率 | `Score_t=\sum_{i=1}^{3}\omega_i z(X_{i,t})` | 期债短周期量价评分构建方法能够将来源文档中的期债评分、指标权重、量价指标信息转化为可回测信号。 |
| 51 | 期权曲面无套利修复与Greeks评估方法 | 股指期货 / 期权 | `\mathcal R=\operatorname{SD}\!\left(\{\sigma_m,\Delta_m,\nu_{m,VaR,m}\}_{m=1}^{M}\right)` | 先在买卖价区间内生成多组满足执行价和日历无套利的期权价格曲面，再对每组曲面计算隐含波动率、Greeks和风险度量，最后用输出离散度量化修复风险。 |
| 52 | 期货技术指标共振筛选方法 | 商品期货 / CTA | `R_t=\mathbf{1}\{MA_t>MA_t^{long}\}\mathbf{1}\{MACD_t>0\}\mathbf{1}\{P_t>Support_t\}` | 期货技术指标共振筛选方法能够将来源文档中的共振信号、短均线、MACD值信息转化为可回测信号。 |
| 53 | 条件VaR和ES的回测检验框架 | 通用 / 跨资产 | `\min_{\theta} \mathcal{L}(\theta) = \sum_{i=1}^{n} \left( \mu_{\tau_n}(x_i) - y_i \right)^2 + \lambda \left\| ` | 通过条件VaR和ES的估计，可以提高极端市场风险的预测准确性，特别是在高频数据中的应用。 |
| 54 | 滚动样本外隐含波动率曲面预测方法 | 股指期货 / 期权 / 通用 / 跨资产 | `R^2_{oos}=1-\frac{\sum_t(\hat y_t-y_t)^2}{\sum_t(y_t-\bar y)^2}` | Method captures option-surface risk robustly. |
| 55 | 神经增强卡尔曼布林带配对流程 | A股 / 股票 / 商品期货 / CTA | `\pi_t=\mathbf{1}\{\|z_t\|>b\}\operatorname{sgn}(-z_t),\quad z_t=\frac{\hat\beta_tX_t-Y_t-\mu_t}{\sigma_t}` | 该方法论从文献明确描述的市场变量构造可复核的单一信号，保留时间窗口、方向性和异常处理约束，用于检验神经增强卡尔曼布林带配对流程对后续收益、波动或流动性状态的解释能力。 |
| 56 | 系数收敛性证明 | 通用 / 跨资产 | `\lim_{N \to \infty} [X_N, U_N]_t \rightarrow -\sigma^2_u M_t` | 通过证明离散时间模型的系数在N趋于无穷时的收敛性，确保模型在连续时间下的有效性。 |
| 57 | 缠论中枢与背驰技术信号构建方法 | A股 / 股票 / 商品期货 / CTA | `\operatorname{Signal}_t=\mathbf{1}\{\operatorname{divergence}_t=1\}` | 对微观成交、盘口或技术状态进行结构化编码，可以提高短周期预测信号的可复现性。 |
| 58 | 缠论技术分析框架 | A股 / 股票 | `[ZD, ZG] = \left[\max_{j \in \{1,2,3\}} d_j,\; \min_{j \in \{1,2,3\}} g_j\right], \quad ZD < ZG \text{背驰条件: } ` | 缠论技术分析框架通过走势终完美、市场自相似性与背驰与三类买卖点三大核心理论，构建了一个基于形态识别与买卖点判定的交易系统。该框架通过严格的形态学与动力学结合，提供了精准的交易信号… |
| 59 | 股指期货多周期择时信号构建方法 | 股指期货 / 期权 | `S_t=\sum_{h\in\{5,20,60\}}\omega_h\operatorname{sign}(R_t^h)` | 股指期货多周期择时信号构建方法能够将来源文档中的择时信号、周期权重、周期收益信息转化为可回测信号。 |
| 60 | 行业与风格资产吸收率指标的构建 | A股 / 股票 | `S_{comb} = \frac{S_{ind} + S_{style}}{2} \quad \text{其中} \quad S_{comb} \geq 0.5 \Rightarrow \text{风险信号} \quad` | 通过扩展吸收率指标至行业与风格资产，可以更好地识别系统性风险。行业吸收率能够刻画行业内部共振程度的变化，而风格资产吸收率则反映资金偏好、估值体系和风格暴露层面的风险出清。 |
| 61 | 资金流驱动筹码峰分布构建方法 | A股 / 股票 / 商品期货 / CTA | `P_t(p)=\sum_i w_{i,t}\mathbf{1}\{P_i\le p\}` | 对微观成交、盘口或技术状态进行结构化编码，可以提高短周期预测信号的可复现性。 |
| 62 | 路径调整反转因子的回测检验框架 | A股 / 股票 | `\tilde{R}_{20,i,t} = \alpha_t + \beta_t \tilde{E}_{20,i,t} + \varepsilon_{i,t}` | 路径调整反转因子的回测检验框架通过路径调整技术，能够有效提升因子的预测能力，相比传统反转因子，路径调整因子在多头年化超额收益、RankIC均值、RankICIR等指标上均有显著提… |
| 63 | 递推筹码分布构建方法 | 通用 / 跨资产 | `C_t(p)=\alpha C_{t-1}(p)+(1-\alpha)\Delta V_t(p)` | 将新成交量按价格分布递推更新筹码成本密度。 |
| 64 | 高频量化研究方法论（Gold trend–momentum bullish regime signal methodo… | 通用 / 跨资产 | `\tilde y_t=\lambda\tilde y_{t-1}+(1-\lambda)y_t,\ z_t=(\Delta\tilde y_t-\mu_{train})/\sigma_{train},\ p_{trend` | Gold trend–momentum bullish regime signal methodology通过公式刻画Forecast-to-Fill: Benchmark-Ne… |

## 周频 (Weekly)（8 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 151策略：指数离散交易组合方法 | 通用 / 跨资产 | `\sigma_I^2=\sum_{i,j}w_iw_j\sigma_i\sigma_j\rho_{ij}` | 先由成分权重、波动率和相关矩阵计算理论指数方差，再与指数期权隐含波动比较，构造成分多头与指数空头的离散组合。 |
| 2 | 151策略：波动率目标风险缩放方法 | 通用 / 跨资产 | `w_t=\min\!\left(w_{max},\frac{\sigma^*}{\hat\sigma_t}\right)` | 以滚动实现波动估计风险资产权重，并设置上限，按周在风险资产与无风险资产之间再平衡。 |
| 3 | CFTC五因子投票择时 | 通用 / 跨资产 | `Vote_t=\mathbf{1}(\sum_{j=1}^{5}\mathbf{1}(s_{j,t}>c_j)\ge 2)` | 将五类CFTC持仓信号按阈值投票决定黄金持仓。 |
| 4 | DL_EM_Dynamic矩阵分解-LSTM-MLP | 通用 / 跨资产 | `h_t=MLP([MF(stock),LSTM(X_{1:t})])` | 从基金选股网络矩阵分解提取静态属性，与LSTM表示拼接后输入MLP形成动态因子。 |
| 5 | Meta_Master元增量风险控制 | 通用 / 跨资产 | `\hat y_t=f_{\theta_t}(X_t),\ \theta_t=Update(\theta_{t-1},D_t)` | 以元增量学习快速更新模型参数，并在损失中加入风格暴露约束。 |
| 6 | 基于PCA斜率因子的期限选择与交易构建 | 债券 / 利率 | `\min_{\mathbf{w}} \mathbf{w}^\top \Sigma \mathbf{w} \text{ s.t. } \mathbf{w}^\top \mathbf{PC1} = 0, \mathbf{w}` | 通过因子归因和风险控制确保策略收益主要来自目标期限利差因子，避免依赖收益率曲线整体下行或利率绝对方向的预测。 |
| 7 | 基于主成分分析的相对价值交易策略构建 | 债券 / 利率 | `\min_{\mathbf{w}} \text{目标函数} \text{ s.t. } \text{约束条件}` | 通过主成分分析提取统计因子，并构建相对价值交易策略，能够稳定优于传统期限利差交易方法，通过控制共同水平风险后保留期限之间的相对定价信息，构建期限篮子，并以厚度选择期限结构、以Z值… |
| 8 | 滚动Lasso因子合成 | 通用 / 跨资产 | `\hat{\beta}_t = \operatorname*{arg\,min}_{\beta}\left\{\lVert y-X\beta\rVert_2^2+\lambda\lVert\beta\rVert_1\ri` | 用滚动Lasso从候选因子中动态选择并合成复合信号。 |

## 月频 (Monthly)（3 条）

| # | 名称 | 资产范围 | 核心公式 (LaTeX) | 核心假设 |
|---:|---|---|---|---|
| 1 | 151策略：收益率曲线蝶式构造方法 | 债券 / 利率 | `P_1+P_3=P_2,\qquad P_1D_1+P_3D_3=P_2D_2` | 先用零成本约束，再用久期美元中性约束求解两端持仓，得到隔离平行移动而暴露曲率的国债蝶式组合。 |
| 2 | GRU-高频量价因子合成：优化组合构建 | 港股 / 港股通 | `Z_t = \frac{1}{2} \left( G_t + H_t \right)` | 引入GRU因子与高频量价因子的等权合成，利用两者的差异化信息特征，可以稳定优于传统单一因子的组合构建。 |
| 3 | 基于因子协方差估计的约束债券对冲优化 | 债券 / 利率 | `\min_h v(h)^\top C_0 v(h) + h^\top Ph` | 引入因子协方差估计误差的约束债券对冲优化方法能够稳定优于传统基线方法，提高债券对冲策略的准确性。 |
