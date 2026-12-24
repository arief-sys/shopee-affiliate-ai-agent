"""Registry of all 12 specialized Shopee Affiliate AI Studio agents."""

from __future__ import annotations

from typing import Dict, List

from shopee_studio.agents.base import AgentContract
from shopee_studio.models.workflow import WorkflowStage

AGENT_CONTRACTS: List[AgentContract] = [
    AgentContract(
        agent_id="master_orchestrator",
        display_name="Master Orchestrator Agent",
        mission="Coordinates delegation, checkpoints, retries, fallbacks, and human approvals.",
        owned_stages=[WorkflowStage.INPUT_RECEIVED, WorkflowStage.EXPORT_READY],
        input_schemas=["ProductInput", "QualityReport"],
        output_schemas=["WorkflowState", "CheckpointRecord"],
        default_task_profile="reasoning",
        required_skills=["antigravity-guide", "writing-plans", "verification-before-completion"],
        required_tools=["workflow_engine", "model_router"],
        mcp_servers=["gemini-api_gemini-api-docs"],
        human_approval_gate=False,
    ),
    AgentContract(
        agent_id="product_intelligence",
        display_name="Product Intelligence Agent",
        mission="Analyzes product images/specs and separates verified facts from assumptions.",
        owned_stages=[WorkflowStage.PRODUCT_ANALYSIS],
        input_schemas=["ProductInput"],
        output_schemas=["ProductIntelligence"],
        default_task_profile="multimodal_analysis",
        required_skills=["gemini-api-dev", "gemini-api-cli"],
        required_tools=["model_router"],
        mcp_servers=["gemini-api_gemini-api-docs"],
    ),
    AgentContract(
        agent_id="marketing_research",
        display_name="Marketing Research Agent",
        mission="Builds audience insights, objections, positioning, and 3+ creative angles.",
        owned_stages=[WorkflowStage.MARKETING_RESEARCH],
        input_schemas=["ProductIntelligence"],
        output_schemas=["MarketingStrategy"],
        default_task_profile="marketing_strategy",
        required_skills=["gemini-api-dev", "brainstorming"],
        required_tools=["model_router"],
        mcp_servers=["gemini-api_gemini-api-docs"],
    ),
    AgentContract(
        agent_id="creative_director",
        display_name="Creative Director Agent",
        mission="Defines visual direction, storytelling structure, pacing, and emotional tone.",
        owned_stages=[WorkflowStage.CREATIVE_BRIEF],
        input_schemas=["MarketingStrategy"],
        output_schemas=["CreativeBrief"],
        default_task_profile="reasoning",
        required_skills=["canva-agent-guide", "figma-use-motion"],
        required_tools=["model_router"],
        mcp_servers=["canva_canva", "figma_figma"],
    ),
    AgentContract(
        agent_id="scriptwriter",
        display_name="Scriptwriter Agent",
        mission="Drafts hooks, scene-by-scene scripts, voiceover text, and CTA variations.",
        owned_stages=[WorkflowStage.SCRIPT_GENERATION, WorkflowStage.SCRIPT_APPROVAL],
        input_schemas=["CreativeBrief"],
        output_schemas=["VideoScript", "ApprovalRecord"],
        default_task_profile="scriptwriting",
        required_skills=["gemini-api-dev"],
        required_tools=["model_router"],
        mcp_servers=["gemini-api_gemini-api-docs"],
        human_approval_gate=True,
    ),
    AgentContract(
        agent_id="voice_production",
        display_name="Voice Production Agent",
        mission="Manages voice profiles, generates ID/EN WAV narration, and validates audio quality.",
        owned_stages=[WorkflowStage.VOICE_GENERATION],
        input_schemas=["VideoScript"],
        output_schemas=["VoiceoverMetadata", "AudioQualityReport"],
        default_task_profile="tts",
        required_skills=["gemini-api-dev", "elevenlabs"],
        required_tools=["gemini_tts", "elevenlabs", "voicestudio"],
        mcp_servers=["elevenlabs_elevenlabs"],
    ),
    AgentContract(
        agent_id="footage_intelligence",
        display_name="Footage Intelligence & Multi-Angle Director",
        mission="Detects scenes, classifies 16 camera angles, builds contact sheets, and selects shots.",
        owned_stages=[WorkflowStage.FOOTAGE_ANALYSIS],
        input_schemas=["ProductInput"],
        output_schemas=[
            "FootageInventory",
            "CameraAngleRecord",
            "SceneBoundary",
            "BestMoment",
            "ShotSelectionPlan",
            "ContactSheetSpec",
        ],
        default_task_profile="multimodal_analysis",
        required_skills=["gemini-api-dev", "gemini-omni-flash-api"],
        required_tools=["ffmpeg", "ffprobe", "model_router"],
        mcp_servers=[],
    ),
    AgentContract(
        agent_id="visual_production",
        display_name="Visual Production Agent",
        mission="Curates authentic product footage and coordinates optional labeled AI B-roll.",
        owned_stages=[WorkflowStage.VISUAL_PRODUCTION, WorkflowStage.STORYBOARD_APPROVAL],
        input_schemas=["ShotSelectionPlan"],
        output_schemas=["ShotSelectionPlan", "ApprovalRecord"],
        default_task_profile="video_generation",
        required_skills=["gemini-omni-flash-api", "kling-ai", "kling-ai-generate-video", "canva-product-ad"],
        required_tools=["gemini_omni", "kling_ai", "canva_canva"],
        mcp_servers=["kling-ai_kling-ai", "canva_canva"],
        human_approval_gate=True,
    ),
    AgentContract(
        agent_id="video_editor",
        display_name="Video Editor Agent",
        mission="Assembles multi-angle edits, motion graphics, overlays, narration sync, and MP4 renders.",
        owned_stages=[WorkflowStage.VIDEO_EDITING, WorkflowStage.RENDERING],
        input_schemas=["ShotSelectionPlan", "VoiceoverMetadata", "OnScreenCaptionTrack"],
        output_schemas=["VersionedArtifact"],
        default_task_profile="fast_utility",
        required_skills=["flexclip-video"],
        required_tools=["ffmpeg", "hyperframes", "openmotion", "flexclip"],
        mcp_servers=["flexclip"],
    ),
    AgentContract(
        agent_id="caption",
        display_name="Caption Intelligence Agent",
        mission="Transcribes narration and produces word-level, mobile-safe dynamic on-screen captions.",
        owned_stages=[WorkflowStage.CAPTION_GENERATION],
        input_schemas=["VoiceoverMetadata"],
        output_schemas=["OnScreenCaptionTrack"],
        default_task_profile="transcription",
        required_skills=["gemini-api-dev"],
        required_tools=["gemini_transcribe", "ffmpeg"],
        mcp_servers=["gemini-api_gemini-api-docs"],
    ),
    AgentContract(
        agent_id="social_packaging",
        display_name="Social Packaging Agent",
        mission="Produces platform-distinct copy, CTAs, hashtags, disclosures, and thumbnail concepts.",
        owned_stages=[],
        input_schemas=["VideoScript", "MarketingStrategy"],
        output_schemas=["SocialPackagingBundle"],
        default_task_profile="scriptwriting",
        required_skills=["canva-instagram-post", "canva-thumbnail-maker", "canva-social-media-campaign"],
        required_tools=["model_router", "canva_canva"],
        mcp_servers=["canva_canva"],
    ),
    AgentContract(
        agent_id="quality_assurance",
        display_name="Quality Assurance Agent",
        mission="Validates video, audio, captions, facts, disclosures, and authentic media compliance.",
        owned_stages=[WorkflowStage.QUALITY_CONTROL, WorkflowStage.FINAL_APPROVAL],
        input_schemas=["VersionedArtifact", "SocialPackagingBundle"],
        output_schemas=["QualityReport", "ApprovalRecord"],
        default_task_profile="quality_decision",
        required_skills=["verification-before-completion", "gemini-api-dev"],
        required_tools=["ffprobe", "ffmpeg", "model_router"],
        mcp_servers=[],
        human_approval_gate=True,
    ),
]


class AgentRegistry:
    def __init__(self, contracts: List[AgentContract] | None = None) -> None:
        self._contracts: Dict[str, AgentContract] = {
            c.agent_id: c for c in (contracts if contracts is not None else AGENT_CONTRACTS)
        }

    def list_agents(self) -> List[AgentContract]:
        return list(self._contracts.values())

    def get(self, agent_id: str) -> AgentContract:
        if agent_id not in self._contracts:
            raise KeyError(f"Unknown agent_id: {agent_id}")
        return self._contracts[agent_id]

    def owner_for_stage(self, stage: WorkflowStage) -> AgentContract | None:
        for contract in self._contracts.values():
            if stage in contract.owned_stages:
                return contract
        return None

    def find_duplicate_stage_owners(self) -> Dict[str, List[str]]:
        stage_map: Dict[str, List[str]] = {}
        for contract in self._contracts.values():
            for stage in contract.owned_stages:
                stage_map.setdefault(stage.value, []).append(contract.agent_id)
        return {k: v for k, v in stage_map.items() if len(v) > 1}
