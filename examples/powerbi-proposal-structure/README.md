# Power BI → AI Ready 提案（Blueprint v2 サンプル・匿名化）

「Power BI 利活用改善」を起点に、**AI ReadyなBI／データ基盤への進化**まで拡張する
ディスカッションペーパー兼 提案書ドラフトを、本リポジトリの **Slide Blueprint v2**
として表現した 10 枚構成のサンプルです。

- **実在企業名・固有情報は含みません。** 顧客は「A社（グローバル製薬企業）」相当、
  既存パートナーは「既存SIパートナー」に匿名化しています。数値は例示です。
- トーンは討議用ドラフト（公開情報と現時点の相談に基づく仮説として、次回打ち合わせで
  確認・補正する前提）。既存基盤・既存パートナーを尊重する立場。

## 収録物

| ファイル | 内容 |
|---|---|
| `proposal.blueprint.json` | 10 枚の Slide Blueprint v2（本リポの正本フォーマット） |
| `proposal-preview.png` | 生成した全 10 枚のプレビュー一覧 |

## 使用レシピ（各スライド）

| # | レシピ | 内容 |
|--:|---|---|
| 1 | process-flow-with-governance | 診断フレーミング（症状→原因層→重点改善→横展開） |
| 2 | layered-architecture-with-learning-loop | 現行環境の仮説（各国ERP→Fabric→Power BI） |
| 3 | evidence-band-with-operating-levers | 「使いづらい」の6層分解 |
| 4 | roadmap-with-execution-lanes | AI Ready 成熟度（原因分析までを初期目標に） |
| 5 | evidence-bridge-with-drivers | 予実差異分析（要因分解ブリッジ・例示） |
| 6 | comparison-matrix-with-decision | ユースケース選定（Value×Readiness×検証可能性） |
| 7 | evidence-band-with-operating-levers | AI ReadyなBIとは（必要な5要素） |
| 8 | capability-map-with-economics | 実装パターン（Semantic起点で段階的に拡張） |
| 9 | roadmap-with-execution-lanes | 12週間の進め方 |
| 10 | process-flow-with-governance | 次回打ち合わせで確認したい事項 |

## 生成・検査

`validate-blueprint` 合格。`build-pptx` → 同リポの Renderer → QA を通し、
**構造QA passed（errors 0）／quality 94・85（指摘0）／layout-diversity passed** を確認済み。

この環境では `@oai/artifact-tool` が利用できないため、`ARTIFACT_TOOL_MODULE` に
Porting Track のレンダラ・アダプタ（`scripts/lib/porting-artifact-tool.mjs`）を指定して
生成しています。Prompt A v3.3・Blueprint v2・レシピ選択・QA閾値は無改変です。

```bash
export ARTIFACT_TOOL_MODULE="$(pwd)/scripts/lib/porting-artifact-tool.mjs"
node scripts/run-pipeline.mjs \
  --blueprint examples/powerbi-proposal-structure/proposal.blueprint.json \
  --outdir <出力先> --basename proposal
```
