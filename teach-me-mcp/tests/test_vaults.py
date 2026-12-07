"""list_vaults : where the vaults of the user are, under the one folder given to the plugin."""

from teach_me.database import vault as vault_module  # the `vault` fixture shadows the module
from teach_me.tools import list_vaults


def test_list_vaults(tmp_path, monkeypatch):
    monkeypatch.delenv(vault_module.VAULT_ENV, raising=False)
    root = tmp_path / "vaults"
    monkeypatch.setenv(vault_module.ROOT_ENV, str(root))
    assert list_vaults() == {"vaults": root.as_posix(), "teach_me": (root / "teach-me").as_posix(), "teach_them": (root / "teach-them").as_posix(), "teacher_vaults": []}
    assert not root.exists()  # asking where the vaults are creates none
    (root / "teach-them" / "sql" / "courses" / "sql-basics").mkdir(parents=True)
    (root / "teach-them" / "python").mkdir()
    (root / "teach-them" / ".trash").mkdir()
    assert list_vaults()["teacher_vaults"] == [
        {"name": "python", "path": (root / "teach-them" / "python").as_posix(), "courses": []},
        {"name": "sql", "path": (root / "teach-them" / "sql").as_posix(), "courses": ["sql-basics"]},
    ]


def test_list_vaults_of_a_vault_used_on_its_own(vault):
    assert list_vaults() == {"vaults": None, "teach_me": vault.as_posix(), "teach_them": None, "teacher_vaults": []}
