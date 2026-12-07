import io
import tarfile
import unittest

from scripts.build_qt_kde_source_catalog import (
    CatalogError, build_catalog, parse_kde_projects, parse_qt_gitmodules,
    resolve_qt_module_origin, parse_kde_archive,
)


class SourceCatalogTests(unittest.TestCase):
    def test_kde_projects_preserve_dependencies_and_branch(self):
        projects = parse_kde_projects([
            {"identifier": "frameworks/kcoreaddons", "default_branch": "kf6", "dependencies": ["frameworks/extra-cmake-modules"]},
        ])
        self.assertEqual("kf6", projects[0]["default_branch"])
        self.assertEqual(["frameworks/extra-cmake-modules"], projects[0]["dependencies"])
        self.assertEqual("https://invent.kde.org/frameworks/kcoreaddons.git", projects[0]["origin"])

    def test_rejects_duplicate_or_unsafe_kde_identifiers(self):
        project = {"identifier": "frameworks/kcoreaddons"}
        with self.assertRaises(CatalogError):
            parse_kde_projects([project, project])
        with self.assertRaises(CatalogError):
            parse_kde_projects([{"identifier": "../evil"}])

    def test_qt_gitmodules_relative_urls_are_normalized(self):
        data = '''
[submodule "qtbase"]
    path = qtbase
    url = ../qtbase.git
[submodule "qtdeclarative"]
    path = qtdeclarative
    url = ../qtdeclarative.git
'''
        modules = parse_qt_gitmodules(data)
        self.assertEqual(2, len(modules))
        self.assertEqual("https://code.qt.io/qt/qtbase.git", modules[0]["origin"])
        self.assertIsNone(modules[0]["dependencies"])
        self.assertEqual("not-provided-by-gitmodules", modules[0]["dependency_resolution"])

    def test_qt_absolute_https_url_is_preserved(self):
        self.assertEqual("https://mirror.example/qtbase.git", resolve_qt_module_origin("https://mirror.example/qtbase.git", "qtbase"))

    def test_rejects_non_https_or_unknown_relative_url(self):
        with self.assertRaises(CatalogError):
            resolve_qt_module_origin("git@code.qt.io:qt/qtbase.git", "qtbase")
        with self.assertRaises(CatalogError):
            resolve_qt_module_origin("../../elsewhere", "qtbase")

    def test_rejects_invalid_qt_metadata(self):
        with self.assertRaises(CatalogError):
            parse_qt_gitmodules("[submodule \"qtbase\"]\n    path = qtbase")
        with self.assertRaises(CatalogError):
            parse_qt_gitmodules("[submodule \"qtbase\"]\n    path = qtbase\n    url = file:///tmp/qtbase")


    def test_parses_real_kde_repo_metadata_archive_layout(self):
        payload = b"identifier: kcoreaddons\nrepopath: frameworks/kcoreaddons\nlifecycle: reviewed\nrepoactive: true\n"
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            info = tarfile.TarInfo("repo-metadata-master/projects-invent/frameworks/kcoreaddons/metadata.yaml")
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
        projects = parse_kde_archive(buffer.getvalue())
        self.assertEqual("kcoreaddons", projects[0]["identifier"])
        self.assertEqual("https://invent.kde.org/frameworks/kcoreaddons.git", projects[0]["origin"])
        self.assertIsNone(projects[0]["default_branch"])
        self.assertEqual("kde-repo-metadata-branch-groups", projects[0]["branch_resolution"])
        self.assertIsNone(projects[0]["dependencies"])
        self.assertEqual("not-collected-from-project-metadata", projects[0]["dependency_resolution"])

    def test_archive_ingests_branch_groups_and_dependency_profiles(self):
        files = {
            "repo-metadata-master/projects-invent/frameworks/kcoreaddons/metadata.yaml": (
                b"identifier: kcoreaddons\nrepopath: frameworks/kcoreaddons\n"
                b"lifecycle: reviewed\nrepoactive: true\n"
            ),
            "repo-metadata-master/projects-invent/frameworks/extra-cmake-modules/metadata.yaml": (
                b"identifier: extra-cmake-modules\nrepopath: frameworks/extra-cmake-modules\n"
                b"lifecycle: reviewed\nrepoactive: true\n"
            ),
            "repo-metadata-master/branch-groups.yaml": (
                b"layers:\n  - latest-kf6\ngroups:\n"
                b"  frameworks/*:\n    latest-kf6: master\n"
                b"  frameworks/kcoreaddons:\n    latest-kf6: kf6\n"
            ),
            "repo-metadata-master/kde-dependencies/kde-dependencies-latest-kf6": (
                b"kcoreaddons: extra-cmake-modules\n"
            ),
            "repo-metadata-master/kde-dependencies/third-party-dependencies": (
                b"kcoreaddons: third-party/cmake\n"
            ),
        }
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            for name, payload in files.items():
                info = tarfile.TarInfo(name)
                info.size = len(payload)
                archive.addfile(info, io.BytesIO(payload))
        projects = {item["identifier"]: item for item in parse_kde_archive(buffer.getvalue())}
        core = projects["kcoreaddons"]
        self.assertEqual("kf6", core["branch_groups"]["latest-kf6"])
        self.assertEqual("branch-group-profiles-ingested", core["dependency_resolution"])
        self.assertEqual("extra-cmake-modules", core["dependency_profiles"]["latest-kf6"][0]["project"])
        self.assertEqual("cmake", core["third_party_dependencies"][0]["source"])

    def test_rejects_empty_kde_archive(self):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz"):
            pass
        with self.assertRaises(CatalogError):
            parse_kde_archive(buffer.getvalue())

    def test_catalog_has_deterministic_hash_and_separate_families(self):
        kde = [{"identifier": "frameworks/kcoreaddons", "dependencies": None, "dependency_resolution": "branch-group-profiles-ingested", "branch_groups": {"latest-kf6": "kf6"}, "dependency_profiles": {"latest-kf6": [{"source": "extra-cmake-modules"}]}, "third_party_dependencies": [{"source": "cmake"}]}]
        qt = '[submodule "qtbase"]\n    path = qtbase\n    url = ../qtbase.git'
        first = build_catalog(kde, qt, "2026-12-05T00:00:00Z")
        second = build_catalog(kde, qt, "2026-12-05T00:00:00Z")
        self.assertEqual(first["catalog_sha256"], second["catalog_sha256"])
        self.assertEqual({"qt", "kde"}, set(first["catalogs"]))
        self.assertFalse(first["policy"]["compatibility_inferred"])
        entry = first["catalogs"]["kde"]["repositories"][0]
        self.assertIsNone(entry["dependencies"])
        self.assertEqual({"latest-kf6": "kf6"}, entry["branch_groups"])
        self.assertEqual("extra-cmake-modules", entry["dependency_profiles"]["latest-kf6"][0]["source"])
        self.assertEqual("cmake", entry["third_party_dependencies"][0]["source"])


if __name__ == "__main__":
    unittest.main()
