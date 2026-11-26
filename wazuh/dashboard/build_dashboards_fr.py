import json
from pathlib import Path


OUTPUT = Path(__file__).with_name("dashboards-fr.ndjson")
ALERTS = "wazuh-alerts-*"
MONITORING = "wazuh-monitoring-*"
EXCLUDED_DATABASE_RULES = range(100510, 100520)


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def count_agg(label):
    return {
        "id": "1",
        "enabled": True,
        "type": "count",
        "schema": "metric",
        "params": {"customLabel": label},
    }


def cardinality_agg(field, label):
    return {
        "id": "1",
        "enabled": True,
        "type": "cardinality",
        "schema": "metric",
        "params": {"field": field, "customLabel": label},
    }


def terms_agg(field, label, size=10, schema="group"):
    return {
        "id": "3" if schema == "group" else "2",
        "enabled": True,
        "type": "terms",
        "schema": schema,
        "params": {
            "field": field,
            "orderBy": "1",
            "order": "desc",
            "size": size,
            "otherBucket": False,
            "otherBucketLabel": "Autres",
            "missingBucket": False,
            "missingBucketLabel": "Valeur manquante",
            "customLabel": label,
        },
    }


def date_agg(field, interval, label, schema="segment", time_range=None):
    params = {
        "field": field,
        "useNormalizedOpenSearchInterval": True,
        "scaleMetricValues": False,
        "interval": interval,
        "drop_partials": False,
        "min_doc_count": 1,
        "extended_bounds": {},
        "customLabel": label,
    }
    if time_range:
        params["timeRange"] = time_range
    return {
        "id": "2",
        "enabled": True,
        "type": "date_histogram",
        "schema": schema,
        "params": params,
    }


def chart_params(chart_type, label, stacked=False, horizontal=False, colors=None):
    series_type = "histogram" if chart_type == "horizontal_bar" else chart_type
    params = {
        "addLegend": True,
        "addTimeMarker": False,
        "addTooltip": True,
        "colorSchema": "Green to Red",
        "categoryAxes": [
            {
                "id": "CategoryAxis-1",
                "labels": {"filter": True, "show": True, "truncate": 100},
                "position": "left" if horizontal else "bottom",
                "scale": {"type": "linear"},
                "show": True,
                "style": {},
                "title": {},
                "type": "category",
            }
        ],
        "grid": {"categoryLines": False},
        "labels": {},
        "legendPosition": "right",
        "seriesParams": [
            {
                "data": {"id": "1", "label": label},
                "drawLinesBetweenPoints": True,
                "interpolate": "linear",
                "lineWidth": 2,
                "mode": "stacked" if stacked else "normal",
                "show": True,
                "showCircles": series_type in ("area", "line"),
                "type": series_type,
                "valueAxis": "ValueAxis-1",
            }
        ],
        "times": [],
        "type": chart_type,
        "valueAxes": [
            {
                "id": "ValueAxis-1",
                "labels": {
                    "filter": False,
                    "rotate": 0,
                    "show": True,
                    "truncate": 100,
                },
                "name": "LeftAxis-1",
                "position": "bottom" if horizontal else "left",
                "scale": {"mode": "normal", "type": "linear"},
                "show": True,
                "style": {},
                "title": {"text": label},
                "type": "value",
            }
        ],
    }
    if colors:
        params["colors"] = colors
    return params


def table_params():
    return {
        "perPage": 10,
        "showMetricsAtAllLevels": False,
        "showPartialRows": False,
        "showTotal": False,
        "totalFunc": "sum",
    }


def metric_params(colors=None, subtext=""):
    colors = colors or [{"from": 0, "to": 10000, "color": "#00A69B"}]
    return {
        "addTooltip": True,
        "addLegend": False,
        "type": "metric",
        "metric": {
            "percentageMode": False,
            "useRanges": True,
            "colorSchema": "Green to Red",
            "colorsRange": colors,
            "labels": {"show": True, "color": "#000000"},
            "invertColors": False,
            "style": {
                "bgFill": "#FFFFFF",
                "bgColor": True,
                "labelColor": True,
                "subText": subtext,
                "fontSize": 60,
            },
        },
    }


def visualization(
    object_id,
    title,
    index_id,
    query,
    query_language,
    visualization_type,
    aggs,
    params,
    description="",
):
    if index_id == ALERTS:
        if query_language == "lucene":
            exclusions = "NOT rule.id:[100510 TO 100519]"
            query = f"({query}) AND ({exclusions})" if query else exclusions
        else:
            exclusions = " and ".join(
                f"not rule.id:{rule_id}" for rule_id in EXCLUDED_DATABASE_RULES
            )
            query = f"({query}) and ({exclusions})" if query else exclusions

    state = {
        "title": title,
        "type": visualization_type,
        "aggs": aggs,
        "params": params,
    }
    ui_state = {}
    if params.get("colors"):
        ui_state = {"vis": {"colors": params.get("colors", {})}}
    return {
        "type": "visualization",
        "id": object_id,
        "attributes": {
            "title": title,
            "visState": compact(state),
            "uiStateJSON": compact(ui_state),
            "description": description,
            "version": 1,
            "kibanaSavedObjectMeta": {
                "searchSourceJSON": compact(
                    {
                        "query": {
                            "query": query,
                            "language": query_language,
                        },
                        "filter": [],
                        "indexRefName": "kibanaSavedObjectMeta.searchSourceJSON.index",
                    }
                )
            },
        },
        "references": [
            {
                "name": "kibanaSavedObjectMeta.searchSourceJSON.index",
                "type": "index-pattern",
                "id": index_id,
            }
        ],
        "migrationVersion": {"visualization": "7.10.0"},
    }


def metric_visualization(
    object_id, title, index_id, query, query_language, agg, colors=None, subtext=""
):
    return visualization(
        object_id,
        title,
        index_id,
        query,
        query_language,
        "metric",
        [agg],
        metric_params(colors, subtext),
    )


def dashboard_panel(object_id, object_type, x, y, width, height, index):
    panel_id = str(index + 1)
    ref_name = f"panel_{index}"
    return (
        {
            "version": "7.10.0",
            "type": object_type,
            "gridData": {
                "x": x,
                "y": y,
                "w": width,
                "h": height,
                "i": panel_id,
            },
            "panelIndex": panel_id,
            "embeddableConfig": {},
            "panelRefName": ref_name,
        },
        {"name": ref_name, "type": object_type, "id": object_id},
    )


def dashboard(object_id, title, description, panels, time_from, time_to="now"):
    panel_json = []
    references = []
    for index, panel in enumerate(panels):
        layout, reference = dashboard_panel(*panel, index=index)
        panel_json.append(layout)
        references.append(reference)
    return {
        "type": "dashboard",
        "id": object_id,
        "attributes": {
            "title": title,
            "description": description,
            "panelsJSON": compact(panel_json),
            "optionsJSON": compact(
                {"useMargins": True, "hidePanelTitles": False}
            ),
            "version": 1,
            "timeRestore": True,
            "timeFrom": time_from,
            "timeTo": time_to,
            "kibanaSavedObjectMeta": {
                "searchSourceJSON": compact(
                    {
                        "query": {"query": "", "language": "kuery"},
                        "filter": [],
                    }
                )
            },
        },
        "references": references,
        "migrationVersion": {"dashboard": "7.9.3"},
    }


def table_visualization(object_id, title, field, field_label, query=""):
    return visualization(
        object_id,
        title,
        ALERTS,
        query,
        "kuery",
        "table",
        [
            count_agg("Nombre d'alertes"),
            terms_agg(field, field_label, schema="bucket"),
        ],
        table_params(),
    )


objects = []

objects.append(
    metric_visualization(
        "dir-agents-actifs",
        "Services opérationnels",
        MONITORING,
        "status:active AND timestamp:[now-20m TO now]",
        "lucene",
        cardinality_agg("name", "Agents actifs / 2"),
        [
            {"from": 0, "to": 0, "color": "#CC5642"},
            {"from": 1, "to": 1, "color": "#CC5642"},
            {"from": 2, "to": 10000, "color": "#00A69B"},
        ],
        "/ 2 agents",
    )
)

objects.append(
    visualization(
        "dir-disponibilite-agents",
        "Agents actifs observés (échantillons)",
        MONITORING,
        "status:active AND (name:webserver OR name:database)",
        "kuery",
        "area",
        [
            count_agg("Échantillons actifs"),
            date_agg("timestamp", "h", "Heure", schema="segment"),
            terms_agg("name", "Agent", schema="group"),
        ],
        chart_params(
            "area",
            "Échantillons actifs",
            stacked=True,
            colors={"database": "#00A69B", "webserver": "#00A69B"},
        ),
        "Chaque point représente les instantanés d'état Wazuh indexés. Les intervalles sans données restent visibles.",
    )
)

objects.append(
    metric_visualization(
        "dir-alertes-critiques",
        "Alertes critiques (niveau ≥ 12)",
        ALERTS,
        "rule.level:[12 TO *] AND @timestamp:[now-24h TO now]",
        "lucene",
        count_agg("Alertes critiques"),
        [
            {"from": 0, "to": 0, "color": "#00A69B"},
            {"from": 1, "to": 5, "color": "#E5AC0E"},
            {"from": 6, "to": 10000, "color": "#CC5642"},
        ],
    )
)

risk_filters = {
    "id": "2",
    "enabled": True,
    "type": "filters",
    "schema": "segment",
    "params": {
        "filters": [
            {
                "input": {"query": "rule.level < 7", "language": "kuery"},
                "label": "Faible (< 7)",
            },
            {
                "input": {
                    "query": "rule.level >= 7 and rule.level <= 11",
                    "language": "kuery",
                },
                "label": "Moyen (7 à 11)",
            },
            {
                "input": {"query": "rule.level >= 12", "language": "kuery"},
                "label": "Élevé (≥ 12)",
            },
        ],
        "otherBucket": False,
        "otherBucketLabel": "Autres",
        "customLabel": "Niveau de risque",
    },
}
objects.append(
    visualization(
        "dir-niveau-risque",
        "Alertes par niveau de risque",
        ALERTS,
        "",
        "kuery",
        "pie",
        [
            count_agg("Alertes"),
            risk_filters,
        ],
        {
            "addLegend": True,
            "addTooltip": True,
            "colorSchema": "Green to Red",
            "isDonut": True,
            "legendPosition": "right",
            "labels": {
                "show": True,
                "values": True,
                "percent": True,
                "truncate": 100,
            },
            "colors": {
                "Faible (< 7)": "#00A69B",
                "Moyen (7 à 11)": "#E5AC0E",
                "Élevé (≥ 12)": "#CC5642",
            },
            "type": "pie",
        },
    )
)

objects.append(
    visualization(
        "dir-tendance-alertes",
        "Tendance des alertes (7 jours)",
        ALERTS,
        "",
        "kuery",
        "area",
        [
            count_agg("Alertes"),
            date_agg(
                "@timestamp",
                "h",
                "Heure",
                schema="segment",
                time_range={"from": "now-7d", "to": "now"},
            ),
        ],
        chart_params("area", "Alertes", colors={"Alertes": "#00A69B"}),
        "La comparaison avec la semaine précédente nécessite 14 jours d'historique, non disponibles actuellement.",
    )
)

objects.append(
    visualization(
        "dir-actifs-exposes",
        "Cinq actifs les plus exposés",
        ALERTS,
        "",
        "kuery",
        "histogram",
        [
            count_agg("Alertes"),
            terms_agg("agent.name", "Agent", size=5, schema="segment"),
        ],
        chart_params(
            "histogram",
            "Alertes",
            horizontal=True,
            colors={"Alertes": "#00A69B"},
        ),
    )
)

objects.append(
    visualization(
        "dir-limites-slo",
        "SLO et budget d'erreur : limites de mesure",
        ALERTS,
        "",
        "kuery",
        "markdown",
        [],
        {
            "fontSize": 12,
            "openLinksInNewTab": False,
            "markdown": (
                "### Limites des mesures\n\n"
                "- **SLO, budget d'erreur sur 30 jours :** historique insuffisant.\n"
                "- **Comparaison avec la semaine précédente :** historique de 14 jours indisponible.\n"
                "- **Incidents ouverts :** aucune source configurée.\n"
                "- **Périmètre :** 2 agents configurés (webserver, database), pas 3.\n"
                "- Les alertes ne permettent pas de calculer le taux de disponibilité "
                "ni les erreurs HTTP en pourcentage."
            ),
        },
    )
)

objects.append(
    {
        "type": "search",
        "id": "dir-dernieres-alertes",
        "attributes": {
            "title": "Dernières alertes",
            "description": "Alertes Wazuh les plus récentes.",
            "columns": [
                "@timestamp",
                "agent.name",
                "rule.level",
                "rule.description",
                "data.srcip",
            ],
            "sort": [["@timestamp", "desc"]],
            "kibanaSavedObjectMeta": {
                "searchSourceJSON": compact(
                    {
                        "query": {
                            "query": " and ".join(
                                f"not rule.id:{rule_id}"
                                for rule_id in EXCLUDED_DATABASE_RULES
                            ),
                            "language": "kuery",
                        },
                        "filter": [],
                        "indexRefName": "kibanaSavedObjectMeta.searchSourceJSON.index",
                    }
                )
            },
        },
        "references": [
            {
                "name": "kibanaSavedObjectMeta.searchSourceJSON.index",
                "type": "index-pattern",
                "id": ALERTS,
            }
        ],
        "migrationVersion": {"search": "7.9.3"},
    }
)

objects.append(
    visualization(
        "tech-filtres-interactifs",
        "Filtres interactifs",
        ALERTS,
        "",
        "kuery",
        "input_control_vis",
        [],
        {
            "controls": [
                {
                    "id": "1",
                    "type": "list",
                    "fieldName": "agent.name",
                    "label": "Agent",
                    "indexPatternRefName": "kibanaSavedObjectMeta.searchSourceJSON.index",
                    "options": {
                        "multiselect": True,
                        "dynamicOptions": True,
                        "dynamicOptionsCount": 10,
                        "sort": "desc",
                        "size": 5,
                    },
                },
                {
                    "id": "2",
                    "type": "list",
                    "fieldName": "rule.level",
                    "label": "Niveau de règle",
                    "indexPatternRefName": "kibanaSavedObjectMeta.searchSourceJSON.index",
                    "options": {
                        "multiselect": True,
                        "dynamicOptions": True,
                        "dynamicOptionsCount": 15,
                        "sort": "desc",
                        "size": 5,
                    },
                },
                {
                    "id": "3",
                    "type": "list",
                    "fieldName": "rule.groups",
                    "label": "Groupe de règles",
                    "indexPatternRefName": "kibanaSavedObjectMeta.searchSourceJSON.index",
                    "options": {
                        "multiselect": True,
                        "dynamicOptions": True,
                        "dynamicOptionsCount": 20,
                        "sort": "desc",
                        "size": 5,
                    },
                },
                {
                    "id": "4",
                    "type": "list",
                    "fieldName": "data.srcip",
                    "label": "IP source",
                    "indexPatternRefName": "kibanaSavedObjectMeta.searchSourceJSON.index",
                    "options": {
                        "multiselect": True,
                        "dynamicOptions": True,
                        "dynamicOptionsCount": 20,
                        "sort": "desc",
                        "size": 5,
                    },
                },
            ],
            "updateFiltersOnChange": True,
            "useTimeFilter": True,
            "pinFilters": False,
            "options": {"darkTheme": False},
        },
        "Sélectionner le groupe syscheck pour examiner les événements FIM.",
    )
)

objects.append(
    visualization(
        "tech-alertes-ressources",
        "Alertes de seuil CPU/RAM (serveur web)",
        ALERTS,
        "rule.groups:resource_monitoring",
        "kuery",
        "area",
        [
            count_agg("Alertes de seuil"),
            date_agg("@timestamp", "m", "Heure", schema="segment"),
            terms_agg("data.metric", "Ressource", schema="group"),
        ],
        chart_params("area", "Alertes de seuil", stacked=True),
        "Ce panneau compte les alertes de seuil, pas les mesures CPU/RAM brutes. Les règles personnalisées de la base de données sont désactivées.",
    )
)

objects.append(
    visualization(
        "tech-erreurs-http",
        "Événements HTTP 4xx/5xx observés",
        ALERTS,
        "rule.groups:web AND data.id:[400 TO 599]",
        "lucene",
        "histogram",
        [
            count_agg("Événements"),
            terms_agg("data.id", "Code HTTP", schema="segment"),
        ],
        chart_params("histogram", "Événements"),
        "Les logs d'accès ne fournissent pas ici le dénominateur des requêtes. Ce graphique n'est pas un taux d'erreur HTTP.",
    )
)

objects.append(
    visualization(
        "tech-niveaux-alertes",
        "Alertes par niveau de règle",
        ALERTS,
        "",
        "kuery",
        "histogram",
        [
            count_agg("Alertes"),
            terms_agg("rule.level", "Niveau", size=16, schema="segment"),
        ],
        chart_params("histogram", "Alertes"),
    )
)

objects.append(
    table_visualization(
        "tech-top-descriptions",
        "Principales descriptions d'alerte",
        "rule.description",
        "Description",
    )
)

objects.append(
    visualization(
        "tech-ip-sources",
        "Principales adresses IP sources",
        ALERTS,
        "",
        "kuery",
        "histogram",
        [
            count_agg("Alertes"),
            terms_agg("data.srcip", "IP source", size=10, schema="segment"),
        ],
        chart_params("histogram", "Alertes"),
    )
)

objects.append(
    metric_visualization(
        "tech-echecs-authentification",
        "Échecs d'authentification observés",
        ALERTS,
        "rule.groups:authentication_failed OR rule.groups:authentication_failure OR rule.groups:sshd",
        "kuery",
        count_agg("Échecs"),
    )
)

objects.append(
    visualization(
        "tech-logique-diagnostic",
        "Logique de diagnostic",
        ALERTS,
        "",
        "kuery",
        "markdown",
        [],
        {
            "fontSize": 12,
            "openLinksInNewTab": False,
            "markdown": (
                "### Diagnostic\n\n"
                "1. **RED dégradé** : examiner l'agent concerné et les alertes "
                "de ressources (saturation ?).\n"
                "2. **USE normal, RED dégradé** : examiner les alertes de "
                "sécurité, les descriptions et les IP sources.\n"
                "3. **Trou de données** : vérifier l'état de l'agent, puis le manager.\n\n"
                "**Filtres utiles :** authentification (`authentication_failed` "
                "ou `sshd`), FIM (`syscheck`), MITRE (`rule.mitre.tactic`, "
                "`rule.mitre.id`)."
            ),
        },
    )
)

objects.append(
    {
        "type": "search",
        "id": "tech-dernieres-alertes",
        "attributes": {
            "title": "Dernières alertes",
            "description": (
                "Pour MITRE, consulter rule.mitre.tactic et rule.mitre.id. "
                "Pour l'intégrité, filtrer rule.groups:syscheck."
            ),
            "columns": [
                "@timestamp",
                "agent.name",
                "rule.level",
                "rule.description",
                "data.srcip",
                "rule.groups",
                "rule.mitre.tactic",
                "rule.mitre.id",
            ],
            "sort": [["@timestamp", "desc"]],
            "kibanaSavedObjectMeta": {
                "searchSourceJSON": compact(
                    {
                        "query": {
                            "query": " and ".join(
                                f"not rule.id:{rule_id}"
                                for rule_id in EXCLUDED_DATABASE_RULES
                            ),
                            "language": "kuery",
                        },
                        "filter": [],
                        "indexRefName": "kibanaSavedObjectMeta.searchSourceJSON.index",
                    }
                )
            },
        },
        "references": [
            {
                "name": "kibanaSavedObjectMeta.searchSourceJSON.index",
                "type": "index-pattern",
                "id": ALERTS,
            }
        ],
        "migrationVersion": {"search": "7.9.3"},
    }
)

objects.append(
    dashboard(
        "vue-direction-synthese-metier",
        "[DIR] Synthèse métier",
        (
            "Vue direction sur les données disponibles. Les agents suivis sont "
            "webserver et database (2 au total). Les panneaux d'état utilisent "
            "les instantanés du monitoring Wazuh. Le panneau SLO documente les "
            "mesures qui ne peuvent pas encore être calculées. Les anciennes "
            "alertes des règles de base de données 100510–100519 sont exclues."
        ),
        [
            ("dir-agents-actifs", "visualization", 0, 0, 24, 8),
            ("dir-alertes-critiques", "visualization", 24, 0, 24, 8),
            ("dir-disponibilite-agents", "visualization", 0, 8, 48, 15),
            ("dir-niveau-risque", "visualization", 0, 23, 24, 15),
            ("dir-tendance-alertes", "visualization", 24, 23, 24, 15),
            ("dir-actifs-exposes", "visualization", 0, 38, 24, 15),
            ("dir-limites-slo", "visualization", 24, 38, 24, 15),
        ],
        "now-7d",
    )
)

objects.append(
    dashboard(
        "vue-exploitation-use-red",
        "[TECH] Exploitation USE/RED",
        (
            "Vue technique, période initiale de 4 heures. Utiliser les contrôles "
            "Agent, Niveau, Groupe et IP source; les clics sur les graphiques "
            "filtrent les autres panneaux. Les anciennes alertes des règles "
            "100510–100519 sont exclues. Les métriques CPU/RAM représentent "
            "des alertes de seuil du serveur web, pas des mesures brutes. Les "
            "requêtes HTTP complètes, le taux d'erreur, la latence p95/p99 et "
            "les métriques de la base ne sont pas disponibles dans l'index "
            "d'alertes actuel. Pour FIM, filtrer le groupe syscheck; pour "
            "MITRE ATT&CK, consulter les champs rule.mitre.tactic et "
            "rule.mitre.id dans Dernières alertes. Activer le rafraîchissement "
            "à 30 s dans le sélecteur d'actualisation."
        ),
        [
            ("tech-filtres-interactifs", "visualization", 0, 0, 48, 14),
            ("tech-alertes-ressources", "visualization", 0, 14, 24, 15),
            ("tech-erreurs-http", "visualization", 24, 14, 24, 15),
            ("tech-niveaux-alertes", "visualization", 0, 29, 24, 15),
            ("tech-top-descriptions", "visualization", 24, 29, 24, 15),
            ("tech-ip-sources", "visualization", 0, 44, 24, 15),
            ("tech-logique-diagnostic", "visualization", 24, 44, 24, 15),
            ("tech-dernieres-alertes", "search", 0, 59, 48, 15),
        ],
        "now-4h",
    )
)


OUTPUT.write_text(
    "\n".join(compact(saved_object) for saved_object in objects) + "\n",
    encoding="utf-8",
)
print(f"Wrote {len(objects)} saved objects to {OUTPUT}")
