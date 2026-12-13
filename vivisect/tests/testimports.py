import vivisect.const as v_const

import vivisect.tests.helpers as helpers
import vivisect.tests.utils as v_t_utils


class ImportCacheTests(v_t_utils.VivTest):
    """
    getImports() caches the list of import locations; the cache must stay in sync with
    the locations and callers must not be able to modify the cached list.
    """

    @classmethod
    def setUpClass(cls):
        super(ImportCacheTests, cls).setUpClass()
        cls.psexec_fn = helpers.getTestPath('windows', 'i386', 'PsExec.exe')

    def setUp(self):
        self.vw = helpers.getTestWorkspace('windows', 'i386', 'PsExec.exe')

    def uncached(self):
        return list(self.vw.getLocations(v_const.LOC_IMPORT))

    def test_getimports_matches_locations(self):
        self.assertTrue(len(self.vw.getImports()) > 0)
        self.assertEqual(self.vw.getImports(), self.uncached())
        # second (cached) call returns the same thing
        self.assertEqual(self.vw.getImports(), self.uncached())

    def test_caller_cannot_mutate_cache(self):
        imports = self.vw.getImports()
        imports.clear()
        self.assertEqual(self.vw.getImports(), self.uncached())
        self.assertTrue(len(self.vw.getImports()) > 0)

    def test_cache_invalidated_on_add_and_delete(self):
        before = self.vw.getImports()

        # find a mapped address that is not a location yet
        va = None
        for mapva, mapsize, mapperm, mapname in self.vw.getMemoryMaps():
            for cand in range(mapva, mapva + mapsize - 8, 4):
                if self.vw.getLocation(cand) is None:
                    va = cand
                    break
            if va is not None:
                break
        self.assertIsNotNone(va)

        self.vw.makeImport(va, 'test.dll', 'TestImport')
        after_add = self.vw.getImports()
        self.assertEqual(after_add, self.uncached())
        self.assertEqual(len(after_add), len(before) + 1)
        self.assertIn(va, [loc[0] for loc in after_add])

        self.vw.delLocation(va)
        after_del = self.vw.getImports()
        self.assertEqual(after_del, self.uncached())
        self.assertEqual(sorted(after_del), sorted(before))

    def test_non_import_locations_do_not_change_result(self):
        before = self.vw.getImports()
        # adding/removing other location types must not corrupt the cached import list
        va = None
        for mapva, mapsize, mapperm, mapname in self.vw.getMemoryMaps():
            for cand in range(mapva, mapva + mapsize - 8, 4):
                if self.vw.getLocation(cand) is None:
                    va = cand
                    break
            if va is not None:
                break
        self.vw.makePointer(va)
        self.assertEqual(self.vw.getImports(), before)
        self.vw.delLocation(va)
        self.assertEqual(self.vw.getImports(), before)
