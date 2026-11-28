from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

DEFAULT_URL = "https://admin.microsoft.com/"

# Header colour for new profiles; change it per profile via Edit.
# Dark enough for the header's white text to stay readable.
DEFAULT_COLOR = "#616161"


@dataclass
class Profile:
    name: str
    url: str = DEFAULT_URL
    color: str = DEFAULT_COLOR
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    # Open tabs (URLs) and the selected tab, restored on next launch.
    tabs: list[str] = field(default_factory=list)
    current_tab: int = 0


class ProfileStore:
    """Loads and saves profiles to ``profiles.json`` inside ``data_dir``.

    Each profile also owns a browser storage directory under
    ``data_dir/browser/<id>`` holding its cookies, cache and local storage,
    so signing in to one profile never leaks into another.

    :param data_dir: The folder to keep profiles and browser data in;
        created if it doesn't exist.
    :type data_dir: Path
    """

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.file = data_dir / "profiles.json"
        self.profiles: list[Profile] = self.load()

    def load(self) -> list[Profile]:
        if not self.file.exists():
            return []
        raw = json.loads(self.file.read_text(encoding="utf-8"))
        return [Profile(**p) for p in raw]

    def save(self) -> None:
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(
            json.dumps([asdict(p) for p in self.profiles], indent=2),
            encoding="utf-8",
        )
        tmp.replace(self.file)

    def storage_dir(self, profile: Profile) -> Path:
        return self.data_dir / "browser" / profile.id

    def get(self, profile_id: str) -> Profile | None:
        return next((p for p in self.profiles if p.id == profile_id), None)

    def add(self, name: str, url: str = DEFAULT_URL) -> Profile:
        profile = Profile(name=name, url=url or DEFAULT_URL)
        self.profiles.append(profile)
        self.save()
        return profile

    def update(self) -> None:
        self.save()

    def remove(self, profile: Profile) -> None:
        self.profiles = [p for p in self.profiles if p.id != profile.id]
        self.save()
        shutil.rmtree(self.storage_dir(profile), ignore_errors=True)
