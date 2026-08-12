# Power BI 提案書ドラフト（16枚構成）— 匿名化サンプル

「Power BI 利活用改善」を起点に、**AI ReadyなBI／データ基盤への進化**まで案件を
拡張する提案書ドラフト（ディスカッションペーパー兼 提案書ドラフト）の 16 枚構成サンプル。

- **実在企業名・固有情報は含みません。** 顧客名は「A社（グローバル製薬企業）」、
  既存パートナーは「既存SIパートナー」に匿名化しています。
- トーンは討議用ドラフト（断定しすぎず、公開情報と現時点の相談に基づく仮説として、
  次回打ち合わせで確認・補正する前提）。既存基盤・既存パートナーを尊重する立場。

## 収録物

| ファイル | 内容 |
|---|---|
| `content-structure.txt` | 16 枚分の構成原稿（タイトル／キーメッセージ／本文／図解） |
| `proposal-structure.pptx` | 生成した編集可能な PowerPoint（表紙＋本文15＋裏表紙 = 17スライド） |
| `proposal-structure-contact-sheet.png` | 全ページのプレビュー一覧 |

## 16 枚の構成

1. 表紙
2. エグゼクティブサマリー（症状→原因層特定→重点改善→横展開）
3. 公開情報から見た現行環境の仮説（各国ERP/D365 → Fabric → D365 Tier2 → Power BI）
4. 今回の問題設定（User → Decision → KPI → Data → BI → Action）
5. 「使いづらい」の6層分解（業務目的／KPI／Semantic/性能/UX/運用）
6. 想定される初期仮説（6仮説を並列で検証）
7. 管理会計ユースケース仮説（予実差異分析）
8. 管理会計の主要ユースケース候補（初期→次期→拡張）
9. AI ReadyなBIとは何か（Data → Semantic → AI Context → Copilot/Agent → Decision）
10. AI Readyユースケースの進化（Ask → Detect → Explain → Predict → Recommend → Act）
11. ユースケース選定方法（6基準 ＋ Value×Data Readiness の4象限で Lighthouse を選ぶ）
12. AI Ready基盤の実装パターン（Semantic → Data Product → Agent → Ontology）
13. 推奨アプローチ（診断 → 選定 → Semantic改善 → AI検証 → 横展開）
14. 初期診断の進め方（Interview/Observe/Analyze/Assess → Heatmap → Roadmap）
15. 12週間の進行イメージ（W1-3 診断 … W10-12 評価）
16. 次回打ち合わせで確認したい事項

## 生成方法・検査についての注記

この .pptx は日本語ビジネススライド生成スキル（雛形 .pptx ＋ python-pptx ＋
機械的レイアウト検査）で生成し、**構造リント（はみ出し・見切れ・ゾーン逸脱・
帯漏出・折返し）を ERROR/WARN ともにゼロ**で通しています。

生成環境の LibreOffice が文書ロード不能だったため、PowerPoint 実描画による
最終目視は未実施です。配布先の PowerPoint／Google スライドで開いて、フォントと
レイアウトの最終確認を行ってください。
