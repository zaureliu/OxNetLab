"""Pydantic schemas exposed by the REST API."""
import json
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

SEVERITY_LEVELS = ("INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL")


class HealthCheck(BaseModel):
    name: str
    status: str
    detail: str


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    database_ok: bool
    collector_running: bool
    last_cycle_ts: float | None = None
    timestamp: datetime
    overall: str = "UNKNOWN"
    checks: list[HealthCheck] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    active_alert_count: int = 0
    monitor_mode: bool = False


class RuntimeInfo(BaseModel):
    app: str
    version: str
    monitor_mode: bool
    readonly: bool
    frozen: bool = False
    bind_host: str = "127.0.0.1"
    bind_port: int = 8000
    started_ts: float | None = None
    last_cycle_ts: float | None = None
    last_cycle_duration_ms: float | None = None
    ws_clients: int = 0
    self_cpu_percent: float | None = None
    self_cpu_host_pct: float | None = None
    self_rss_mb: float | None = None
    collector_running: bool = False


class AvailabilityMap(BaseModel):
    cpu: str = "AVAILABLE"
    ram: str = "AVAILABLE"
    disk: str = "AVAILABLE"
    network: str = "AVAILABLE"
    identity: str = "AVAILABLE"
    process_count: str = "AVAILABLE"


class DiskInfo(BaseModel):
    mount: str
    total_gb: float
    free_gb: float
    used_gb: float
    percent: float
    read_bps: float | None = None
    write_bps: float | None = None
    health: str = "HEALTHY"


class ProcessInfo(BaseModel):
    pid: int
    name: str
    cpu_percent: float
    rss_mb: float


class SystemSnapshot(BaseModel):
    ts: float
    cpu_total: float
    cpu_per_core: list[float]
    cpu_freq_mhz: float | None = None
    ram_used_mb: float
    ram_available_mb: float
    ram_percent: float
    disks: list[DiskInfo]
    disk_total_gb: float
    disk_free_gb: float
    disk_percent: float
    upload_bps: float
    download_bps: float
    uptime_seconds: float
    process_count: int
    hostname: str = ""
    os_name: str = ""
    active_interface: str | None = None
    active_ipv4: str | None = None
    bytes_sent: int = 0
    bytes_recv: int = 0
    availability: AvailabilityMap = Field(default_factory=AvailabilityMap)
    thread_count: int | None = None
    swap_percent: float | None = None
    swap_used_mb: float | None = None
    disk_read_bps: float | None = None
    disk_write_bps: float | None = None
    packets_sent: int | None = None
    packets_recv: int | None = None
    errors_in: int | None = None
    errors_out: int | None = None
    drops_in: int | None = None
    drops_out: int | None = None
    errors_in_delta: int | None = None
    errors_out_delta: int | None = None
    drops_in_delta: int | None = None
    drops_out_delta: int | None = None
    tcp_connections: int | None = None
    link_speed_mbps: int | None = None
    link_util_pct: float | None = None
    top_processes: list[ProcessInfo] = Field(default_factory=list)
    cycle_duration_ms: float | None = None
    backend_uptime_seconds: float | None = None
    self_cpu_percent: float | None = None
    self_cpu_host_pct: float | None = None
    self_rss_mb: float | None = None
    cpu_temp_c: float | None = None
    ws_clients: int | None = None


class InterfaceInfo(BaseModel):
    name: str
    ipv4: list[str] = []
    ipv6: list[str] = []
    mac: str | None = None
    is_up: bool | None = None
    speed_mbps: int | None = None
    sent_bps: float = 0.0
    recv_bps: float = 0.0
    bytes_sent: int = 0
    bytes_recv: int = 0
    packets_sent: int = 0
    packets_recv: int = 0
    errors_in: int = 0
    errors_out: int = 0
    drops_in: int = 0
    drops_out: int = 0
    errors_in_delta: int = 0
    errors_out_delta: int = 0
    drops_in_delta: int = 0
    drops_out_delta: int = 0
    link_util_pct: float | None = None


class NetworkInfo(BaseModel):
    ts: float
    interfaces: list[InterfaceInfo]
    upload_bps: float
    download_bps: float
    active_interface: str | None = None
    active_ipv4: str | None = None


class TargetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    address: str = Field(min_length=1, max_length=253)
    enabled: bool = True

    @field_validator("name", "address")
    @classmethod
    def strip_value(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be empty or whitespace")
        return value


class TargetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    address: str | None = Field(default=None, min_length=1, max_length=253)
    enabled: bool | None = None

    @field_validator("name", "address")
    @classmethod
    def strip_value(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("must not be empty or whitespace")
        return value


class TargetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    address: str
    enabled: bool
    created_at: datetime


class TargetStatusOut(TargetOut):
    online: bool | None = None
    current_latency_ms: float | None = None
    latency_min_ms: float | None = None
    latency_max_ms: float | None = None
    latency_avg_ms: float | None = None
    jitter_ms: float | None = None
    packet_loss_pct: float = 0.0
    latency_p95_ms: float | None = None
    session_availability_pct: float = 0.0
    samples_in_window: int = 0
    consecutive_failures: int = 0
    last_check_ts: float | None = None
    last_error: str | None = None


class DnsDomainConfig(BaseModel):
    domains: list[str] = Field(min_length=0, max_length=32)

    @field_validator("domains")
    @classmethod
    def clean_domains(cls, value: list[str]) -> list[str]:
        cleaned = [d.strip().lower() for d in value if d.strip()]
        if len(cleaned) != len(value):
            raise ValueError("domains must not be empty strings")
        for domain in cleaned:
            if len(domain) > 253 or not all(ch.isalnum() or ch in ".-" for ch in domain):
                raise ValueError(f"invalid domain: {domain!r}")
        return cleaned


class DnsRunRequest(BaseModel):
    domain: str = Field(min_length=1, max_length=253)


class DnsResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    domain: str
    resolver: str
    success: bool
    ips: list[str]
    duration_ms: float | None
    error: str | None
    ts: float

    @field_validator("ips", mode="before")
    @classmethod
    def decode_ips(cls, value: object) -> list[str]:
        if isinstance(value, str):
            return json.loads(value)
        return value  # type: ignore[return-value]


def _clean_endpoint_name(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("must not be empty or whitespace")
    return value


def _clean_endpoint_url(value: str) -> str:
    value = value.strip()
    if not value.lower().startswith(("http://", "https://")):
        raise ValueError("URL must start with http:// or https://")
    return value


class HttpEndpointCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=9, max_length=2048)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_endpoint_name(value)

    @field_validator("url")
    @classmethod
    def require_scheme(cls, value: str) -> str:
        return _clean_endpoint_url(value)


class HttpEndpointUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    url: str | None = Field(default=None, min_length=9, max_length=2048)
    enabled: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return None if value is None else _clean_endpoint_name(value)

    @field_validator("url")
    @classmethod
    def require_scheme(cls, value: str | None) -> str | None:
        return None if value is None else _clean_endpoint_url(value)


class HttpEndpointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    url: str
    enabled: bool
    created_at: datetime


class HttpEndpointStatusOut(HttpEndpointOut):
    online: bool | None = None
    last_status_code: int | None = None
    last_response_ms: float | None = None
    last_check_ts: float | None = None
    last_error: str | None = None


class HttpResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    endpoint_id: int
    url: str
    status_code: int | None
    online: bool
    duration_ms: float | None
    error: str | None
    ts: float


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    type: str
    severity: str
    title: str
    description: str
    source: str
    observed_value: float | None
    threshold: float | None
    status: str
    acknowledged: bool
    occurrence_count: int
    first_seen_at: datetime
    last_seen_at: datetime
    resolved_at: datetime | None


class AlertAckRequest(BaseModel):
    acknowledged: bool = True


class SettingsOut(BaseModel):
    values: dict[str, str]


class SettingsUpdate(BaseModel):
    values: dict[str, str] = Field(min_length=1)


class MetricPoint(BaseModel):
    ts: float
    cpu_total: float
    ram_percent: float
    upload_bps: float
    download_bps: float


class MetricsHistory(BaseModel):
    points: list[MetricPoint]
    count: int


class LatencyPoint(BaseModel):
    ts: float
    latency_ms: float | None
    success: bool


class LatencyHistory(BaseModel):
    target_id: int
    points: list[LatencyPoint]
    count: int


class ExportMeta(BaseModel):
    dataset: str
    format: str
    rows: int
    minutes: int
