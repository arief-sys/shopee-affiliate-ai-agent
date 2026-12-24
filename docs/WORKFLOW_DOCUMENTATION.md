# Workflow Documentation — 16-Stage Resumable State Machine

Programmatic source of truth: `STAGE_SPECS` in `src/shopee_studio/workflow/engine.py`.

| # | Stage | Agent | Input Schema | Output Schema | Human Gate | Retries |
|---|---|---|---|---|---|---|
| 1 | `INPUT_RECEIVED` | `master_orchestrator` | `ProductInput` | `ProductInput` | No | 1 |
| 2 | `PRODUCT_ANALYSIS` | `product_intelligence` | `ProductInput` | `ProductIntelligence` | No | 2 |
| 3 | `MARKETING_RESEARCH` | `marketing_research` | `ProductIntelligence` | `MarketingStrategy` | No | 2 |
| 4 | `CREATIVE_BRIEF` | `creative_director` | `MarketingStrategy` | `CreativeBrief` | No | 2 |
| 5 | `SCRIPT_GENERATION` | `scriptwriter` | `CreativeBrief` | `VideoScript` | No | 2 |
| 6 | `SCRIPT_APPROVAL` | `scriptwriter` | `VideoScript` | `ApprovalRecord` | **Yes** | 0 |
| 7 | `VOICE_GENERATION` | `voice_production` | `VideoScript` | `VoiceoverMetadata` | No | 2 |
| 8 | `FOOTAGE_ANALYSIS` | `footage_intelligence` | `ProductInput` | `FootageInventory` | No | 2 |
| 9 | `VISUAL_PRODUCTION` | `visual_production` | `ShotSelectionPlan` | `ShotSelectionPlan` | No | 2 |
| 10 | `STORYBOARD_APPROVAL` | `visual_production` | `ShotSelectionPlan` | `ApprovalRecord` | **Yes** | 0 |
| 11 | `VIDEO_EDITING` | `video_editor` | `ShotSelectionPlan` | `VersionedArtifact` | No | 2 |
| 12 | `CAPTION_GENERATION` | `caption` | `VoiceoverMetadata` | `OnScreenCaptionTrack` | No | 2 |
| 13 | `RENDERING` | `video_editor` | `OnScreenCaptionTrack` | `VersionedArtifact` | No | 2 |
| 14 | `QUALITY_CONTROL` | `quality_assurance` | `VersionedArtifact` | `QualityReport` | No | 1 |
| 15 | `FINAL_APPROVAL` | `quality_assurance` | `QualityReport` | `ApprovalRecord` | **Yes** | 0 |
| 16 | `EXPORT_READY` | `master_orchestrator` | `QualityReport` | `SocialPackagingBundle` | No | 0 |

## Resumability & Idempotency
- State is persisted after every transition to `projects/<slug>/state/workflow_state.json`.
- Immutable checkpoint snapshots are written to `projects/<slug>/checkpoints/<stage>_v<n>.json`.
- `can_skip_stage(state, stage)` returns `True` when a stage already holds an approved checkpoint, preventing redundant regeneration or re-spending API credits.
- `QUALITY_CONTROL` blocks advancing to `EXPORT_READY` unless `QualityReport.export_ready` is `True` and `FINAL_APPROVAL` is explicitly approved by the human operator.
