# ARCHITECTURE.md — Shopee Affiliate AI Studio

> **Version:** 1.0.0 (Phases 1–8 Complete)

---

## 1. Overall System Architecture

```mermaid
flowchart TD
    Human["Human Operator (Product URL, Photos, Raw Footage, Specs)"] --> CLI["CLI (run-e2e, render-slideshow, plan-broll) / Antigravity Orchestrator"]
    CLI --> MO["MasterOrchestratorAgent"]
    MO --> Engine["ProductionWorkflowEngine (16-Stage State Machine)"]
    Engine --> Agents["12 Specialized Agents (AgentRegistry — All Implemented)"]
    Engine --> Router["ModelRouter (config/models.json)"]
    Engine --> Providers["ProviderRegistry (config/providers.json)"]

    Agents --> Router
    Agents --> Providers

    Providers --> Voice["VoiceProvider (Gemini TTS, ElevenLabs MCP*, VoiceStudio**)"]
    Providers --> Video["VideoEngineProvider (FFmpeg 9.1, HD Photo Slideshow, HyperFrames, OpenMotion, OpenMontage**)"]
    Providers --> Media["MediaProviderOrchestrator (Dreamina MCP*, Kling MCP*, Omni 1.2, FlexClip, InVideo, HeyGen, Wan)"]

    Engine --> State["Checkpoints & Versioned Artifacts (projects/<slug>/)"]
    Graph["Local AST Knowledge Graph Builder"] --> GraphDocs["docs/graph/* (Report, MMD, JSON)"]
    Audit["EnvironmentInspector (Read-Only)"] --> AuditDocs["docs/audit/*"]

    Voice -.->|"AGPL-3.0 Out-of-Process"| IsolatedVS["VoiceStudio HTTP/CLI"]
    Video -.->|"AGPL-3.0 Out-of-Process"| IsolatedOM["OpenMontage Subprocess"]
```

---

## 2. Agent Collaboration Flow

```mermaid
flowchart LR
    MO["Master Orchestrator"] --> PI["Product Intelligence"]
    PI --> MR["Marketing Research"]
    MR --> CD["Creative Director"]
    CD --> SW["Scriptwriter"]
    SW -->|"Human Gate: Script"| VP["Voice Production"]
    SW --> FI["Footage Intelligence"]
    VP --> VSP["Visual Production"]
    FI --> VSP
    VSP -->|"Human Gate: Storyboard"| VE["Video Editor"]
    VE --> CAP["Caption Agent"]
    CAP --> SP["Social Packaging"]
    VE --> RENDER["FFmpeg / HyperFrames Render"]
    RENDER --> QA["Quality Assurance"]
    SP --> QA
    QA -->|"Human Gate: Final Approval"| OUT["Export Ready Package"]
```

---

## 3. Data Flow & Canonical Artifacts

```mermaid
flowchart LR
    In["ProductInput"] --> PIntel["product_intelligence.json"]
    PIntel --> Mkt["marketing_strategy.json"]
    Mkt --> Brief["creative_brief.json"]
    Brief --> Script["video_script.json"]
    Script --> Audio["voiceover.wav + voiceover_metadata.json + audio_quality_report.json"]
    RawVid["Raw Multi-Angle Footage"] --> Foot["FOOTAGE_INVENTORY.JSON + CAMERA_ANGLES.JSON + SCENE_DETECTION.JSON + BEST_MOMENTS.JSON + SHOT_SELECTION.JSON + CONTACT_SHEET.JPG"]
    Audio --> Edit["Timeline / HyperFrames Composition"]
    Foot --> Edit
    Edit --> Cap["on_screen_captions.json / .ass"]
    Cap --> MP4["final_video_1080x1920.mp4"]
    Script --> Social["social_packaging.json"]
    MP4 --> QAR["quality_report.json"]
    Social --> QAR
```

---

## 4. Production Pipeline State Machine (16 Stages)

```mermaid
stateDiagram-v2
    [*] --> INPUT_RECEIVED
    INPUT_RECEIVED --> PRODUCT_ANALYSIS
    PRODUCT_ANALYSIS --> MARKETING_RESEARCH
    MARKETING_RESEARCH --> CREATIVE_BRIEF
    CREATIVE_BRIEF --> SCRIPT_GENERATION
    SCRIPT_GENERATION --> SCRIPT_APPROVAL
    SCRIPT_APPROVAL --> VOICE_GENERATION: Human Approved
    VOICE_GENERATION --> FOOTAGE_ANALYSIS
    FOOTAGE_ANALYSIS --> VISUAL_PRODUCTION
    VISUAL_PRODUCTION --> STORYBOARD_APPROVAL
    STORYBOARD_APPROVAL --> VIDEO_EDITING: Human Approved
    VIDEO_EDITING --> CAPTION_GENERATION
    CAPTION_GENERATION --> RENDERING
    RENDERING --> QUALITY_CONTROL
    QUALITY_CONTROL --> FINAL_APPROVAL: Critical Checks Passed
    FINAL_APPROVAL --> EXPORT_READY: Human Approved
    EXPORT_READY --> [*]
```

---

## 5. MCP Topology

```mermaid
flowchart LR
    AGY["Google Antigravity Host"] --> DocsMCP["gemini-api_gemini-api-docs (Verified)"]
    AGY --> ElevenMCP["elevenlabs_elevenlabs MCP (Verified, eleven_v4)"]
    AGY --> KlingMCP["kling-ai_kling-ai MCP (Verified, Credits)"]
    AGY --> DreamMCP["dreamina_dreamina MCP (Verified, Seedance/Veo/Wan)"]
    AGY --> GraphMCP["graphify_graphify MCP (Verified, Indexed)"]
    AGY --> FlexMCP["flexclip MCP (72 tools, EDITOR_NOT_CONNECTED)"]
    AGY --> CanvaMCP["canva_canva MCP (38 tools, OAuth)"]
    AGY --> FigmaMCP["figma_figma MCP (60 tools, OAuth)"]
    AGY -.->|"Optional"| OpenMotionMCP["OpenMotion Streamable HTTP MCP"]
    AGY -.->|"Optional"| InVideoMCP["InVideo Remote MCP"]
```

---

## 6. Model Routing Architecture

```mermaid
flowchart TD
    Req["Agent Task Request (task_profile, optional preferred_model)"] --> Router["ModelRouter"]
    Router --> CheckDep{"Deprecated or Invalid ID?"}
    CheckDep -->|"Yes (e.g. Omni 2.1, gemini-2.5)"| SubLog["Log Explicit Substitution & Select Verified Replacement"]
    CheckDep -->|"No"| CheckAlias{"IDE Tier Alias?"}
    CheckAlias -->|"Yes (e.g. Gemini Neon High)"| MapAPI["Map to Public API ID (gemini-4-neon) & Log"]
    CheckAlias -->|"No"| Primary["Select Primary Model for Task Profile"]
    SubLog --> Fallback["Attach Verified Fallback Chain"]
    MapAPI --> Fallback
    Primary --> Fallback
    Fallback --> Decision["RoutingDecision (provider, resolved_model, substituted, reason)"]
```

---

## 7. Media Provider Architecture

```mermaid
flowchart TD
    Base["Provider Base Contracts"] --> VP["VoiceProvider"]
    Base --> VE["VideoEngineProvider"]
    Base --> MP["MediaGenerationProvider"]

    VP --> GTTS["GeminiTTSProvider (gemini-3.8-flash-tts)"]
    VP --> EL["ElevenLabsProvider (OAuth MCP / API)"]
    VP --> VS["VoiceStudioProvider (AGPL-3.0 Isolated HTTP)"]

    VE --> FFM["FFmpegEngine (9.1 Verified + HD Photo Slideshow)"]
    VE --> HF["HyperFramesEngine (Apache-2.0 HTML-to-MP4)"]
    VE --> OM["OpenMotionEngine (Apache-2.0 MCP/Studio)"]
    VE --> OMT["OpenMontageEngine (AGPL-3.0 Isolated Subprocess)"]

    MP --> DR["DreaminaProvider (OAuth MCP Verified)"]
    MP --> KL["KlingAIProvider (OAuth MCP Verified, Credits)"]
    MP --> GO["GeminiOmniProvider (gemini-omni-1.2-flash)"]
    MP --> FC["FlexClipProvider (Local MCP, EDITOR_NOT_CONNECTED)"]
    MP --> IV["InVideoProvider (Remote MCP)"]
    MP --> HG["HeyGenProvider (REST v3 / MCP)"]
    MP --> WN["WanProvider (DashScope REST)"]
```
