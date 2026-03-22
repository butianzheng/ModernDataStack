"""元数据与项目配置统一聚合入口"""
import re
from pathlib import Path

from ops.config_loader import (
    get_conf_dir,
    get_project_root,
    load_db2_config,
    load_domain_registry,
    load_export,
    load_field_dictionary,
    load_quality_rules,
    load_runtime,
    load_sources,
)
from ops.config_validator import normalize_config


REF_PATTERN = re.compile(r"""ref\(\s*['"]([A-Za-z0-9_]+)['"]\s*\)""")


def _list_dbt_models(project_root: Path) -> list[dict]:
    models_dir = project_root / "dbt_project" / "models"
    rows = []
    if not models_dir.is_dir():
        return rows

    for path in sorted(models_dir.rglob("*.sql")):
        sql_text = path.read_text(encoding="utf-8")
        rows.append(
            {
                "name": path.stem,
                "path": str(path),
                "layer": path.parent.name,
                "relative_path": str(path.relative_to(project_root)),
                "refs": REF_PATTERN.findall(sql_text),
            }
        )
    return rows


def _dedupe_ordered(items: list[str]) -> list[str]:
    seen = set()
    result = []
    for item in items:
        if not item or item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def _infer_model_domains(dbt_models: list[dict], initial_map: dict[str, list[str]]) -> dict[str, list[str]]:
    model_domain_map = {name: _dedupe_ordered(list(domains or [])) for name, domains in initial_map.items()}
    changed = True
    while changed:
        changed = False
        for model in dbt_models:
            refs = model.get("refs") or []
            if not refs:
                continue

            inherited_domains = []
            for ref_name in refs:
                inherited_domains.extend(model_domain_map.get(ref_name) or [])

            merged = _dedupe_ordered((model_domain_map.get(model["name"]) or []) + inherited_domains)
            if merged != (model_domain_map.get(model["name"]) or []):
                model_domain_map[model["name"]] = merged
                changed = True

    return model_domain_map


def load_project_context() -> dict:
    """统一加载运行配置、metadata 真源与 dbt 模型注册"""
    project_root = Path(get_project_root())
    conf_dir = Path(get_conf_dir())
    generated_root = project_root
    try:
        conf_dir.relative_to(project_root)
    except ValueError:
        generated_root = conf_dir.parent

    runtime_config = normalize_config("runtime", load_runtime())
    sources_config = normalize_config("sources", load_sources())
    export_config = normalize_config("export", load_export())
    quality_rules_config = normalize_config("quality_rules", load_quality_rules())
    registry = normalize_config("domain_registry", load_domain_registry())
    field_dictionary = normalize_config("field_dictionary", load_field_dictionary())
    db2_config = load_db2_config(required=False)

    dbt_models = _list_dbt_models(project_root)
    dbt_model_names = sorted({item["name"] for item in dbt_models})

    raw_sources = sources_config.get("sources") or []
    raw_domains = registry.get("domains") or []
    raw_fields = field_dictionary.get("fields") or []

    source_map = {}
    sources = []
    for item in raw_sources:
        source_item = dict(item)
        source_item["enabled"] = bool(source_item.get("enabled", True))
        sources.append(source_item)
        if source_item.get("name"):
            source_map[source_item["name"]] = source_item

    domain_map = {}
    domains = []
    model_domain_map = {}
    for item in raw_domains:
        source_context = source_map.get(item.get("source_name"), {})
        domain_item = {
            "domain": item.get("domain"),
            "source_name": item.get("source_name"),
            "stg_model": item.get("stg_model"),
            "mart_models": list(item.get("mart_models") or []),
            "is_core": bool(item.get("is_core", False)),
            "raw_table": source_context.get("raw_table"),
            "source_type": source_context.get("source_type"),
            "source_enabled": bool(source_context.get("enabled", True)),
        }
        domains.append(domain_item)
        domain_name = domain_item.get("domain")
        if domain_name:
            domain_map[domain_name] = domain_item

        for model_name in [domain_item.get("stg_model"), *(domain_item.get("mart_models") or [])]:
            if not model_name:
                continue
            model_domain_map.setdefault(model_name, []).append(domain_name)

    model_domain_map = _infer_model_domains(dbt_models, model_domain_map)

    fields = []
    for item in raw_fields:
        domain_name = item.get("domain")
        domain_context = domain_map.get(domain_name, {})
        field_item = {
            "domain": domain_name,
            "raw_name": item.get("raw_name"),
            "canonical_name": item.get("canonical_name"),
            "zh_name": item.get("zh_name"),
            "description": item.get("description"),
            "required_level": item.get("required_level"),
            "source_name": domain_context.get("source_name"),
            "stg_model": domain_context.get("stg_model"),
            "mart_models": list(domain_context.get("mart_models") or []),
            "is_core": bool(domain_context.get("is_core", False)),
            "raw_table": domain_context.get("raw_table"),
        }
        fields.append(field_item)

    return {
        "project_root": str(project_root),
        "generated_dir": str(generated_root / "generated"),
        "generated_metadata_dir": str(generated_root / "generated" / "metadata"),
        "runtime_config": runtime_config,
        "sources_config": sources_config,
        "export_config": export_config,
        "quality_rules_config": quality_rules_config,
        "registry": registry,
        "field_dictionary": field_dictionary,
        "db2_config": db2_config,
        "dbt_models": dbt_models,
        "dbt_model_names": dbt_model_names,
        "dbt_model_name_set": set(dbt_model_names),
        "sources": sources,
        "source_map": source_map,
        "domains": domains,
        "domain_map": domain_map,
        "model_domain_map": model_domain_map,
        "fields": fields,
    }


def load_metadata() -> dict:
    """兼容旧接口，返回统一项目上下文"""
    return load_project_context()
