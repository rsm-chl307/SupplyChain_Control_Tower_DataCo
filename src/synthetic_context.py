"""Local synthetic harness capabilities only; no Brief/UI/provider integration.

The interpreter and fixture/runner code are trusted. HMAC and object registration
reject caller data, not arbitrary code execution or introspection in this process.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import stat
import tempfile
import time

import pandas as pd

from src.scenario_comparison import ARTIFACT_TABLES, ComparisonInput, validate_comparison_input

_FIXTURE = Path(__file__).resolve().parents[1] / 'examples/planning/synthetic_demo'
_APPROVED = {
    'config.json': '6611a61d72433729241c584438d641d2ef4290716fcdc5177b4baf244e521904',
    'demand.csv': 'fb2f44256bc4ea28e22ed9900818ec7f44e35683da8c694bd1228d2540cfcc68',
    'external_receipts.csv': 'f5ad33a2dc7fef667c4a33ba6812b9fe7519723629a3aad2f7ea634bec1c106c',
    'initial_inventory.csv': '11baf5c688fb1287624fa7cecaaccf489f39bd7bfe32c17191d5187d1d19fc1c',
    'plants.csv': '457033301960c8441008d608ba7d057a03e485f47f92d0ebb430bd95237e6f12',
    'product_plant_mapping.csv': 'a485d4fc94ca1d0e4aad9a5d91fe4858fe4f35d8560872c39141d7d15c604d53',
    'products.csv': '892df8d8e478d4d253c8b8a42f253eeb218df32939c8781c0c6e161921732cfb',
    'weekly_capacity.csv': 'ee782c07e0f1062d7d7e83c46d33b1e68cfcdfd75f129572974a1e4102e82569',
    'workload_factors.csv': '1d801e1491eb3ccae4623c4ba9790abade79a10b149eee174271fdbdbe177dbb',
}

# Extended demo (Owner decision 2026-12-05, Copilot item 9c/10): 3 plants, 24 products, 16 weeks.
# Same pinned-bytes admission as v1_1; the Copilot uses it when the active run is the extended demo.
_EXTENDED_ID = 'extended_v1'
_EXTENDED_FIXTURE = Path(__file__).resolve().parents[1] / 'examples/planning/synthetic_realistic'
_EXTENDED_APPROVED = {
    'config.json': '0a1976a09f873ecbdb7b818a942159971d7e00f9e554c8714afa8e2f6c9c7605',
    'demand.csv': '39f1a33a381cca773d12be7be624887b08f600668586f3d3b2d5797acd89ec09',
    'external_receipts.csv': 'a1457e4c76d76da97cc52578a23e38285f6ad8a76f67ad1809f7e48f4631a2e7',
    'initial_inventory.csv': 'f53bbe624462ce6ff089bd78fe5f3de16989ee4eaf347c75443430ebc2ebe2fb',
    'plants.csv': '38d04b3bec39d752cf2b636be4e91ebc77bf8fcf99b4d06baa41949d6a4c67c9',
    'product_plant_mapping.csv': '355af912b9dea252f89e88907df55e9a982a902be9412c52cc8fffd651869aad',
    'products.csv': '4478b05ee0efa97d1f39d25d9791b44b68d3c685275c8fef2e8d4c76950fc5a3',
    'weekly_capacity.csv': '25efba45c4d36006e47eb96e628b633b83ff4be4e302e7f7f0955568ba3a21d2',
    'workload_factors.csv': '01febc8269c2b41758c24b8e64594f5983adfcff9fbfffd857bc80e92aac7fba',
}

# Published-run admission (Owner decision 2026-12-05, Copilot item 9c): the Copilot may read a plan the user
# uploaded and planned. Its raw CSVs are gone after planning, so the harness copies the already published Run
# (manifest and artifacts), re-checks every artifact digest and the lifecycle, and never re-runs or edits it.
_PUBLISHED_RUN_ID = 'published_run'
_PUBLISHED_DATA_MODES = ('SYNTHETIC_DEMO', 'USER_DATA')
# Line/material artifacts (enterprise realism phase, SCOPE WP-H): a published Run may carry
# them, but the Copilot reads only ARTIFACT_TABLES; these names are tolerated, never read.
_TOLERATED_EXTRA_ARTIFACTS = frozenset({'line_results', 'material_results', 'planned_purchase_orders',
                                        'past_due_releases', 'line_material_kpis', 'material_master', 'line_master'})
# Validated line and material inputs of the Run (Owner 2026-12-30): needed by the what-if, so they are copied, hashed
# and captured like the other evidence. Absent in single-pool Runs; the last ones are optional in a line plan.
LINE_INPUT_ARTIFACTS = ('line_input_lines', 'line_input_line_calendar', 'line_input_line_products',
                        'line_input_changeovers', 'line_input_materials', 'line_input_bom',
                        'line_input_material_stock', 'line_input_open_pos')

# Separate P5 admission. The manifest itself is pinned in trusted code; a
# caller-supplied manifest or path is never an authority to add fixture bytes.
_P5_LOW_RISK_ID = 'p5_low_risk_v1'
_P5_LOW_RISK_FIXTURE = Path(__file__).resolve().parents[1] / 'tests/fixtures/p5_low_risk_v1'
_P5_LOW_RISK_MANIFEST_SHA256 = 'dcf2b12d858ef343147a05252a31544d1dc45af6965bdcba5a407fd22abac600'


class ContextRejected(ValueError):
    """Authorization or immutable evidence binding could not be established."""


@dataclass(frozen=True, slots=True)
class SyntheticContext:
    issuer_id: str
    run_id: str
    scenario: str
    manifest_sha256: str
    artifact_hashes: tuple[tuple[str, str], ...]
    expires_at: float
    nonce: str
    signature: str


@dataclass(frozen=True, slots=True)
class VerifiedIdentity:
    """Verification result only: no path, table access, or reusable load authority."""
    run_id: str
    scenario: str
    manifest_sha256: str
    artifact_hashes: tuple[tuple[str, str], ...]


def _read_at(directory_fd: int, name: str) -> bytes:
    if not isinstance(name, str) or Path(name).name != name or name in ('.', '..'):
        raise ContextRejected('Invalid direct-file name')
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ContextRejected('Regular file required')
        with os.fdopen(os.dup(fd), 'rb') as stream:
            value = stream.read(8 * 1024 * 1024 + 1)
        if len(value) > 8 * 1024 * 1024:
            raise ContextRejected('Harness file exceeds bound')
        return value
    finally:
        os.close(fd)


def _directory(path: Path) -> int:
    """Walk every component without following directory symlinks."""
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.absolute().parts[1:]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        return fd
    except BaseException:
        os.close(fd)
        raise


def _read_p5_low_risk_at(fd: int) -> tuple[dict[str, str], dict[str, bytes]]:
    """Verify a directory descriptor against the code-pinned P5 manifest."""
    raw = _read_at(fd, 'MANIFEST.json')
    if hashlib.sha256(raw).hexdigest() != _P5_LOW_RISK_MANIFEST_SHA256:
        raise ContextRejected('P5 fixture manifest changed')
    manifest = json.loads(raw)
    approved = manifest['files_sha256']
    if (set(manifest) != {'fixture_version', 'data_mode', 'files_sha256'}
            or manifest['fixture_version'] != 'p5-low-risk-v1'
            or manifest['data_mode'] != 'SYNTHETIC_DEMO'
            or type(approved) is not dict
            or set(approved) != set(_APPROVED)
            or any(type(value) is not str or len(value) != 64
                   or any(ch not in '0123456789abcdef' for ch in value)
                   for value in approved.values())):
        raise ContextRejected('P5 fixture manifest invalid')
    payloads = {name: _read_at(fd, name) for name in _APPROVED}
    if any(hashlib.sha256(payloads[name]).hexdigest() != approved[name] for name in _APPROVED):
        raise ContextRejected('P5 fixture bytes changed')
    return approved, payloads


def _read_p5_low_risk_fixture() -> tuple[dict[str, str], dict[str, bytes]]:
    """Read only the registered directory, with a code-pinned manifest and bytes."""
    try:
        fd = _directory(_P5_LOW_RISK_FIXTURE)
        try:
            return _read_p5_low_risk_at(fd)
        finally:
            os.close(fd)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ContextRejected('P5 fixture admission rejected') from exc


class SyntheticHarness:
    """Create one disposable Run from pinned fixture bytes. No path import API.

    Keep the instance in trusted local code. Use as a context manager. Construction
    executes the existing deterministic runner only in a fresh temporary folder.
    """
    def __init__(self, *, fixture_id: str = 'v1_1', run_dir: Path | None = None) -> None:
        if type(fixture_id) is not str or fixture_id not in {'v1_1', _EXTENDED_ID, _P5_LOW_RISK_ID, _PUBLISHED_RUN_ID}:
            raise ContextRejected('Unknown synthetic fixture identity')
        if (fixture_id == _PUBLISHED_RUN_ID) != (run_dir is not None):
            raise ContextRejected('A published Run folder is required only for the published-run admission')
        self._fixture_id = fixture_id
        self._temp = tempfile.TemporaryDirectory(prefix='sct-synthetic-context-')
        self._closed = False
        self._issued: dict[str, SyntheticContext] = {}
        self._content_checked: set[tuple] = set()  # Bindings (hashes of every file) that passed _inspect.
        self._secret = secrets.token_bytes(32)
        self._issuer = secrets.token_hex(16)
        try:
            if fixture_id == _PUBLISHED_RUN_ID:
                self._admit_published_run(Path(run_dir))
                return
            if fixture_id in ('v1_1', _EXTENDED_ID):
                folder, approved = ((_FIXTURE, _APPROVED) if fixture_id == 'v1_1'
                                    else (_EXTENDED_FIXTURE, _EXTENDED_APPROVED))
                fixture_fd = _directory(folder)
                try:
                    payloads = {name: _read_at(fixture_fd, name) for name in approved}
                finally:
                    os.close(fixture_fd)
                if any(hashlib.sha256(payloads[n]).hexdigest() != h for n, h in approved.items()):
                    raise ContextRejected('Synthetic fixture provenance mismatch')
                self._approved = approved
            else:
                self._approved, payloads = _read_p5_low_risk_fixture()
            self._config = json.loads(payloads['config.json'])
            names = {v['path'] for v in self._config['files'].values()}
            if (self._config['data_mode'] != 'SYNTHETIC_DEMO'
                    or names != set(self._approved) - {'config.json'}
                    or (fixture_id == _P5_LOW_RISK_ID
                        and self._config.get('assumption_version') != 'p5-low-risk-synthetic-v1')):
                raise ContextRejected('Unapproved fixture configuration')
            root = Path(self._temp.name)
            inputs = root / 'inputs'
            inputs.mkdir()
            for name, value in payloads.items():
                (inputs / name).write_bytes(value)
            from src.run_planning import run_csv_planning
            outputs = run_csv_planning(self._config, inputs_dir=inputs, output_root=root / 'runs')
            # The runner's return is constrained to this freshly owned workspace.
            path = outputs['run_manifest'].parent
            if path.parent != root / 'runs' or path.is_symlink():
                raise ContextRejected('Unexpected harness output location')
            self._run_path = path
            self._source_hashes = {str((inputs / n).resolve()): self._approved[n] for n in names}
            self._binding, self._scenarios = self._inspect()
        except BaseException:
            self.close()
            raise

    def _admit_published_run(self, run_dir: Path) -> None:
        """Copy one published Run into the owned workspace and verify it as the harness Run."""
        if run_dir.is_symlink() or not run_dir.is_dir():
            raise ContextRejected('Published Run folder required')
        source_fd = _directory(run_dir)
        try:
            raw = _read_at(source_fd, 'run_manifest.json')
            manifest = json.loads(raw)
            line_inputs = [n for n in LINE_INPUT_ARTIFACTS if n in manifest['Artifacts']]
            names = ['run_manifest.json'] + [manifest['Artifacts'][n]['Path'] for n in [*ARTIFACT_TABLES, *line_inputs]]
            if any('/' in n or n.startswith('.') for n in names):
                raise ContextRejected('Unapproved artifact path')
            payloads = {n: raw if n == 'run_manifest.json' else _read_at(source_fd, n) for n in names}
        finally:
            os.close(source_fd)
        if (manifest.get('Data_Mode') not in _PUBLISHED_DATA_MODES
                or not isinstance(manifest.get('Run_ID'), str) or manifest['Run_ID'] != run_dir.name):
            raise ContextRejected('Unapproved Run provenance')
        target = Path(self._temp.name) / 'runs' / manifest['Run_ID']
        target.mkdir(parents=True)
        for name, value in payloads.items():
            (target / name).write_bytes(value)
        self._config = manifest['Configuration']
        self._approved = {}
        self._run_path = target
        self._source_hashes = manifest.get('Source_Hashes')
        self._binding, self._scenarios = self._inspect()

    def __enter__(self) -> SyntheticHarness:
        return self

    def __exit__(self, *args) -> None:
        self.close()

    def close(self) -> None:
        self._closed = True
        self._issued.clear()
        self._secret = b''
        self._temp.cleanup()

    def _inspect(self, capture: dict[str, bytes] | None = None) -> tuple[tuple[str, str, tuple[tuple[str, str], ...]], tuple[str, ...]]:
        """Read only own Run; verify data without following recorded source paths."""
        try:
            if self._fixture_id == _P5_LOW_RISK_ID:
                approved, _ = _read_p5_low_risk_fixture()
                if approved != self._approved:
                    raise ContextRejected('P5 fixture identity changed')
            fd = _directory(self._run_path)
            try:
                raw = _read_at(fd, 'run_manifest.json')
                if capture is not None:
                    capture['run_manifest'] = raw
                m = json.loads(raw)
                modes = _PUBLISHED_DATA_MODES if self._fixture_id == _PUBLISHED_RUN_ID else ('SYNTHETIC_DEMO',)
                if (m.get('Run_ID') != self._run_path.name
                        or m.get('Data_Mode') not in modes
                        or m.get('Configuration') != self._config
                        or m.get('Source_Hashes') != self._source_hashes
                        or not set(ARTIFACT_TABLES) <= set(m.get('Artifacts', {})) <= (
                            set(ARTIFACT_TABLES) | _TOLERATED_EXTRA_ARTIFACTS | set(LINE_INPUT_ARTIFACTS))):
                    raise ContextRejected('Unapproved Run provenance')
                contents, hashes = {}, []
                line_inputs = [n for n in LINE_INPUT_ARTIFACTS if n in m['Artifacts']]
                for name in [*ARTIFACT_TABLES, *line_inputs]:
                    entry = m['Artifacts'][name]
                    if entry['Path'] != name + '.csv':
                        raise ContextRejected('Unapproved artifact path')
                    data = _read_at(fd, entry['Path'])
                    if capture is not None:
                        capture[name] = data
                    digest = hashlib.sha256(data).hexdigest()
                    if digest != entry['SHA256']:
                        raise ContextRejected('Artifact digest mismatch')
                    contents[name] = data
                    hashes.append((name, digest))
                scenarios = tuple(s['Scenario'] for s in self._config['scenarios'])
                binding = (m['Run_ID'], hashlib.sha256(raw).hexdigest(), tuple(sorted(hashes)))
                # Every call reads and hashes all files again. Parsing and validating depend only on those bytes, so
                # they are done once per content: one scenario read repeated them 29 times (Copilot timeout S02.1).
                if binding in self._content_checked:
                    return binding, scenarios
                tables = {}
                for name, table in ARTIFACT_TABLES.items():
                    entry, data = m['Artifacts'][name], contents[name]
                    header = pd.read_csv(BytesIO(data), nrows=0)
                    ids = [c for c in header if c in ['Run_ID', 'Schema_Version', 'Scenario',
                           'Plant_ID', 'Product Card Id', 'Product Name', 'Receipt_ID', 'Order Item Id',
                           'Source_Record_ID'] or c.endswith('_Version')]
                    frame = pd.read_csv(BytesIO(data), converters={c: str for c in ids})
                    if 'Order_Date' in frame:
                        frame['Order_Date'] = pd.to_datetime(frame.Order_Date, errors='raise')
                    if type(entry['Rows']) is not int or len(frame) != entry['Rows']:
                        raise ContextRejected('Artifact row-count mismatch')
                    if frame.empty and name != 'external_receipts':
                        raise ContextRejected('Required artifact is empty')
                    tables[table] = frame
                for scenario in scenarios:
                    validate_comparison_input(ComparisonInput(m, tables, scenario))
                # Check lifecycle even if a corrupt configuration has no scenarios.
                if not scenarios or any(m.get(k) != v for k, v in [
                    ('Execution_Status', 'SUCCEEDED'), ('Validation_Status', 'PASSED'),
                    ('Publication_Status', 'PUBLISHED'), ('Schema_Version', 'sequential_v1')]):
                    raise ContextRejected('Run is not valid and published')
                self._content_checked.add(binding)
                return binding, scenarios
            finally:
                os.close(fd)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ContextRejected('Harness publication evidence rejected') from exc

    def _signature(self, c: SyntheticContext) -> str:
        payload = json.dumps([c.issuer_id, c.run_id, c.scenario, c.manifest_sha256,
                              c.artifact_hashes, c.expires_at, c.nonce], allow_nan=False).encode()
        if self._fixture_id == _P5_LOW_RISK_ID:
            payload += b'|' + _P5_LOW_RISK_ID.encode() + b'|' + _P5_LOW_RISK_MANIFEST_SHA256.encode()
        return hmac.new(self._secret, payload, hashlib.sha256).hexdigest()

    def issue(self, scenario: str) -> SyntheticContext:
        if self._closed or scenario not in self._scenarios:
            raise ContextRejected('Harness closed or scenario not approved')
        binding, scenarios = self._inspect()
        if binding != self._binding or scenarios != self._scenarios:
            raise ContextRejected('Evidence changed since harness publication')
        run, digest, artifacts = binding
        c = SyntheticContext(self._issuer, run, scenario, digest, artifacts,
                             time.monotonic() + 300, secrets.token_hex(24), '')
        object.__setattr__(c, 'signature', self._signature(c))
        self._issued[c.nonce] = c
        return c

    def verify(self, context: SyntheticContext) -> VerifiedIdentity:
        # These checks run before any evidence/file access.
        if self._closed or type(context) is not SyntheticContext:
            raise ContextRejected('Context was not issued by this live harness')
        try:
            registered = self._issued.get(context.nonce) is context
        except (TypeError, AttributeError):
            registered = False
        if not registered:
            raise ContextRejected('Context was not issued by this live harness')
        try:
            authentic = (context.issuer_id == self._issuer
                          and hmac.compare_digest(context.signature, self._signature(context))
                          and time.monotonic() < context.expires_at)
        except (ValueError, TypeError):
            authentic = False
        if not authentic:
            raise ContextRejected('Context authentication or expiry failed')
        binding, scenarios = self._inspect()
        if (binding != self._binding or context.scenario not in scenarios
                or binding != (context.run_id, context.manifest_sha256, context.artifact_hashes)):
            raise ContextRejected('Context evidence binding failed')
        return VerifiedIdentity(context.run_id, context.scenario,
                                context.manifest_sha256, context.artifact_hashes)

    def snapshot(self, context: SyntheticContext) -> tuple[tuple[str, bytes], ...]:
        """Authorized, revalidated immutable bytes; never exposes a load path.

        The captured bytes are exactly those inspected, preventing a later
        consumer from reopening paths after verification. No planning execution.
        """
        self.verify(context)  # Authentication/expiry checked before any read.
        captured: dict[str, bytes] = {}
        binding, scenarios = self._inspect(capture=captured)
        if (binding != (context.run_id, context.manifest_sha256, context.artifact_hashes)
                or context.scenario not in scenarios):
            raise ContextRejected('Snapshot evidence changed')
        return tuple(sorted(captured.items()))
