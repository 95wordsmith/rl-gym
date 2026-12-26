"""Episode runtime: gym packages, isolation, snapshots, diffs and the Environment (spec §3, §5)."""

from .context import context_fields, context_spec, context_values, display_name
from .diff import compute_diff, describe_schema, diff_dumps, dump_database, hash_dump, is_internal, state_hash
from .environment import (
    SUBMIT_TOOL_SPEC,
    Environment,
    EpisodeConfigError,
    EpisodeEvaluator,
    EpisodeStateError,
    EpisodeView,
    principal_summary,
    resolve_principal,
)
from .manager import EnvManager, InstanceInfo, InstanceNotFound
from .package import GymPackage, GymPackageError, UntrustedPackageError, compute_package_hash
from .registry import GymNotFound, GymRegistry, version_key
from .samples import DatabaseSource, ToolSample, environment_samples, sample_object, tool_errors, tool_samples
from .seeds import SeedCatalog, SeedCheck, SeedNotFound, SeedRejected, check_seed, slugify_seed_id
from .seedsql import SeedSqlError, freeze_time, run_script, split_statements
from .snapshots import SnapshotNotFound, SnapshotStore
from .sqlguard import SqlGuardError, assert_read_only_sql
from .sqlite_backend import (
    SEED_INFO_TABLE,
    DbHandle,
    SeedSource,
    backup_database,
    build_template,
    copy_database,
    ensure_template,
    integrity_problems,
    open_sqlite,
    package_default_seed,
    read_seed_info,
    sqlite_session,
    template_file,
)

__all__ = [name for name in dir() if not name.startswith("_")]
