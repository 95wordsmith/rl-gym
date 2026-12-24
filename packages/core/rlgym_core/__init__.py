"""Shared contracts for the RL Gym platform (spec §4). Import from here."""

from .common import (
    INTERNAL_TABLE_PREFIX,
    SCHEMA_VERSION,
    canonical_json,
    content_hash,
    ensure_utc,
    parse_iso,
    sha256_hex,
    to_iso,
    utcnow,
)
from .episode import (
    Action,
    EpisodeConfig,
    EpisodeStatus,
    FinalAnswerAction,
    GymEnv,
    Observation,
    SnapshotRef,
    StateDiffSummary,
    StepInfo,
    StepResult,
    TableChangeCounts,
    ToolCallAction,
    parse_action,
)
from .evaluation import (
    CollateralFinding,
    EvaluationReport,
    GymValidationReport,
    ValidationCheck,
    ValidationReport,
)
from .export import ExportMetadata, ExportRewards, TrainingExportRecord
from .llm import (
    Capabilities,
    ConnectionStatus,
    Message,
    ModelConfig,
    ModelPricing,
    ModelResponse,
    SamplingParams,
    ToolCall,
    Usage,
)
from .manifest import (
    DEFAULT_SEED_ID,
    SEED_ID_PATTERN,
    ActingPrincipal,
    DatabaseSpec,
    EnvironmentSpec,
    GymLimits,
    GymManifest,
    GymView,
    RuntimeSpec,
    SeedDatabaseSpec,
)
from .sft import (
    SFT_DEFAULT_THINKING_FIELD,
    SFT_EXPORT_FORMATS,
    SFT_EXPORT_SCHEMA_VERSION,
    SftOrigin,
    SftRole,
    SftSettings,
    SftState,
    SftToolCall,
    SftToolResult,
    SftTurn,
    sft_export_schema,
    sft_thinking_field_problem,
)
from .state import ColumnInfo, ForeignKeyInfo, RowChange, SchemaInfo, StateDiff, TableInfo, summarize_changes
from .task import (
    EpisodeSettings,
    GymRef,
    InitialStateRef,
    Limits,
    OracleAction,
    RetryPolicy,
    RewardConfig,
    SamplingOverrides,
    ShapingConfig,
    SuccessCriteria,
    TaskDefinition,
    ToolPolicy,
    default_collateral_verifier,
)
from .tools import (
    STANDARD_ERROR_CODES,
    SUBMIT_FINAL_ANSWER_TOOL,
    ErrorCode,
    ToolDefinition,
    ToolErrorPayload,
    ToolExample,
    ToolMeta,
    ToolResult,
    ToolsFile,
    ToolSpec,
)
from .trajectory import (
    TERMINAL_RUN_STATUSES,
    TRUNCATION_REASONS,
    GymSnapshotInfo,
    ModelConfigSnapshot,
    RunConfigSnapshot,
    RunOutcome,
    RunRecord,
    RunStatus,
    StepType,
    TerminationReason,
    TrajectoryStep,
)
from .verifiers import (
    OPERATORS,
    VERIFIER_TYPES,
    AllowedChange,
    CompositeVerifier,
    ExpectedChange,
    LlmJudgeVerifier,
    PythonVerifier,
    SqlExpect,
    SqlVerifier,
    StateDiffVerifier,
    ToolOutputVerifier,
    Verifier,
    VerifierBase,
    VerifierResult,
    iter_verifiers,
)

__all__ = [name for name in dir() if not name.startswith("_")]
