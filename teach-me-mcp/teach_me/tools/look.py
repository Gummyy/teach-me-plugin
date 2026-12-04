"""The Obsidian settings and the colours of the vault."""

from typing import Optional

from teach_me import obsidian
from teach_me.database import vault
from teach_me.errors import ToolError

CHOICE_FILE = "obsidian.json"
"""`.teach-me/obsidian.json` : {"declined": true} when the student didn't want the settings of teach-me."""


def _choice_file():
    return vault.vault_path() / ".teach-me" / CHOICE_FILE


def obsidian_state() -> dict:
    """{"set_up", "scheme", "declined"} : whether the vault has the settings of teach-me, its colours, and whether the student declined them."""
    root = vault.vault_path()
    choice = vault.read_json(_choice_file()) if _choice_file().is_file() else {}
    return {"set_up": obsidian.is_set_up(root), "scheme": obsidian.current_scheme(root), "declined": bool(choice.get("declined"))}


def setup_obsidian(scheme: Optional[str] = None, decline: bool = False) -> dict:
    """Writes the Obsidian settings of teach-me into the vault, or changes its colours. Call it only when the student agreed : when `start_session` offers it (an existing vault without them), or when the student asks for other colours. It keeps every setting of the student : it only adds what is missing (core plugins, hotkeys, Home as bookmark and home page, the colours of the graph, the teach-me look as CSS snippets).

    Args:
        scheme (Optional[str]): The colours : "bear" (the default, the caramel and cream of the teach-me bear), "forest", "ocean" or "plum", each in a light and a dark version. None keeps the current ones.
        decline (bool): True when the student doesn't want the settings : nothing is written, and start_session stops offering them.

    Returns:
        dict: {"changes", "scheme", "schemes", "next_step"} : the files written (relative to the vault), the colours of the vault, every scheme with its description, and what to tell the student
    """
    root = vault.vault_path()
    schemes = {name: value.description for name, value in obsidian.SCHEMES.items()}
    if decline:
        vault.write_json(_choice_file(), {"declined": True})
        return {"changes": [], "scheme": obsidian.current_scheme(root), "schemes": schemes, "next_step": "Nothing written. Tell the student they can ask for it any time."}
    if scheme is not None and scheme not in obsidian.SCHEMES:
        raise ToolError(f"Unknown scheme '{scheme}'. Use one of : {', '.join(obsidian.SCHEMES)}.")
    if obsidian.is_set_up(root) and scheme is not None:
        changes = obsidian.set_scheme(root, scheme)
    else:
        changes = obsidian.apply(root, "student", scheme)
    if _choice_file().is_file():
        _choice_file().unlink()
    return {
        "changes": changes,
        "scheme": obsidian.current_scheme(root),
        "schemes": schemes,
        "next_step": (
            "Tell the student, in one or two sentences, that Obsidian shows the change once the vault is reloaded "
            "(run `obsidian reload` when the Obsidian command line answers, otherwise ask them to close and open the vault), "
            "and that they can change the colours any time : by asking you, or in Settings → Appearance → CSS snippets "
            "(one teach-me-scheme-… at a time)."
            if changes
            else "Nothing to change : the vault already has these settings."
        ),
    }
