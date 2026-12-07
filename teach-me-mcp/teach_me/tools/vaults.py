"""Where the vaults of the user are : the `teach-me` vault of the student, and the vaults of the courses a teacher prepares."""

from teach_me.database import vault


def list_vaults() -> dict:
    """Tells where the user's vaults are, under the one folder they gave to the plugin : `teach-me/`, the vault of the courses they learn, and `teach-them/<course>/`, one self contained vault per course they prepare for their students. `teach-them` calls it to find the vault of a course, or where the vault of a new course goes. It reads no note and creates nothing.

    Returns:
        dict: {"vaults": the folder of the vaults (None when the user gave none : ask them for the folder of the vault instead), "teach_me": the folder of the teach-me vault, "teach_them": the folder holding the vaults of the teacher's courses (the vault of a new course is `<teach_them>/<slug of the course>`), "teacher_vaults": [{"name": str, "path": str, "courses": the slugs of its courses}]}
    """
    root = vault.vaults_root()
    return {
        "vaults": root.as_posix() if root else None,
        "teach_me": vault.vault_folder().as_posix(),
        "teach_them": (root / vault.TEACHER_FOLDER).as_posix() if root else None,
        "teacher_vaults": [
            {
                "name": path.name,
                "path": path.as_posix(),
                "courses": sorted(course.name for course in (path / "courses").glob("*") if course.is_dir()),
            }
            for path in vault.teacher_vaults()
        ],
    }
