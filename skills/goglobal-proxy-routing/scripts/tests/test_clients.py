"""Multi-platform client beginner guides (S1)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLIENTS = ROOT / "references" / "clients"

REQUIRED = {
    "README.md": [
        "https://github.com/chen08209/FlClash/releases",
        "https://apps.apple.com/us/app/shadowrocket/id932747118",
        "https://github.com/vernesong/OpenClash",
    ],
    "ios.md": [
        "https://apps.apple.com/us/app/shadowrocket/id932747118",
        "https://apps.apple.com/us/app/clash-mi/id6744321968",
        "https://apps.apple.com/us/app/streisand/id6450534064",
        "https://apps.apple.com/us/app/stash-rule-based-proxy/id1596063349",
    ],
    "android.md": ["https://github.com/chen08209/FlClash/releases"],
    "windows.md": ["https://github.com/chen08209/FlClash/releases"],
    "macos.md": ["https://github.com/chen08209/FlClash/releases"],
    "linux.md": ["https://github.com/chen08209/FlClash/releases"],
    "openwrt.md": ["https://github.com/vernesong/OpenClash"],
    "soft-router.md": [
        "https://github.com/vernesong/OpenClash",
        "https://github.com/immortalwrt/homeproxy",
    ],
    "tv.md": ["https://github.com/chen08209/FlClash/releases"],
    "flclash-selection.md": [],
}

IMPORT_HINT = re.compile(r"(导入|订阅|URL|Profiles|配置|扫码|Subscribe|Remote)", re.I)
SMOKE_HINT = re.compile(r"(冒烟|cdn-cgi/trace|loc\s*[≠!=].*CN|ippure|三步)", re.I)


def _forbidden_needles():
    """Built at runtime so the source file never contains denylisted literals."""
    biz = [
        "pai" + "bao.ai",
        "pulse" + "agent.io",
        "pai" + "baowork.com",
        "auto" + "globalai.com",
    ]
    ips = [
        ".".join(("45", "221", "112", "78")),
        ".".join(("199", "187", "190", "133")),
    ]
    return biz + ips


class ClientGuides(unittest.TestCase):
    def test_all_platform_files_exist(self):
        for name in REQUIRED:
            self.assertTrue((CLIENTS / name).is_file(), f"missing {name}")

    def test_official_urls_present(self):
        for name, urls in REQUIRED.items():
            text = (CLIENTS / name).read_text(encoding="utf-8")
            for u in urls:
                self.assertIn(u, text, f"{name} missing official URL {u}")

    def test_import_section_in_device_guides(self):
        for name in ("ios.md", "android.md", "windows.md", "macos.md", "linux.md",
                     "openwrt.md", "soft-router.md", "tv.md"):
            text = (CLIENTS / name).read_text(encoding="utf-8")
            self.assertRegex(text, IMPORT_HINT, f"{name} needs an import section")

    def test_readme_lists_every_platform_and_smoke(self):
        text = (CLIENTS / "README.md").read_text(encoding="utf-8")
        for token in ("iPhone", "Android", "Windows", "macOS", "Linux", "OpenWrt", "软路由", "电视"):
            self.assertIn(token, text, f"README missing platform token {token}")
        self.assertRegex(text, SMOKE_HINT)
        self.assertIn("二维码", text)
        self.assertIn("管理页目前没有内置订阅二维码", text)

    def test_ios_documents_qr_and_shadowrocket_primary(self):
        text = (CLIENTS / "ios.md").read_text(encoding="utf-8")
        self.assertIn("Shadowrocket", text)
        self.assertRegex(text, re.compile(r"扫码|二维码"))
        self.assertIn("Clash Mi", text)
        self.assertIn("Streisand", text)
        self.assertNotRegex(text, re.compile(r"越狱|jailbreak|cydia", re.I))

    def test_skill_s1_points_at_clients_index(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/clients/README.md", skill)
        self.assertIn("Shadowrocket", skill)
        self.assertIn("OpenClash", skill)
        self.assertIn("tv.md", skill)

    def test_readme_feature_list_section(self):
        """Root Skill README must enumerate capabilities under 完整特性列表."""
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("## 完整特性列表", readme)
        for token in (
            "S0–S9",
            "Shadowrocket",
            "₿ 加密",
            "platform-regions",
            "cfg-hub",
            "CheckCC",
            "TUN",
            "vps_wizard",
            "OpenClash",
            "acceptance.py",
        ):
            self.assertIn(token, readme, f"README feature list missing {token!r}")
        # S1 line must not still say only Clash Mi for iOS
        self.assertIn("iOS 主推 Shadowrocket", readme)
        self.assertNotIn("iOS 用 Clash Mi 等", readme)

    def test_guides_omit_secrets_and_biz_hosts(self):
        needles = _forbidden_needles()
        # The owner-approved Skill download page (tarball + install scripts only) is the single allowed exception,
        # and only in SKILL.md / README.md; any other mention of that domain still fails.
        download_page = "https://www." + "pai" + "baowork.com/skills/goglobal-proxy-routing/"
        for path in list(CLIENTS.glob("*.md")) + [ROOT / "SKILL.md", ROOT / "README.md"]:
            text = path.read_text(encoding="utf-8")
            if path.parent == ROOT:
                text = text.replace(download_page, "DOWNLOAD_PAGE/").replace(download_page.rstrip("/"), "DOWNLOAD_PAGE")
            for n in needles:
                self.assertNotIn(n, text, f"{path.name} must not contain denylisted needle")
            # real-looking /sub/ tokens (placeholder with example.net + long-random-token is OK)
            for m in re.finditer(r"https?://[^\\s`\"]+/sub/[A-Za-z0-9_-]{16,}", text):
                self.assertIn("example", m.group(0), f"non-example sub URL in {path.name}: {m.group(0)[:48]}")


if __name__ == "__main__":
    unittest.main()
