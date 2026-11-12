from django.test import SimpleTestCase

from matching.scoring import Profile, score


class ScoringTests(SimpleTestCase):
    def test_same_person_high(self):
        a = Profile(names=["nguyen van an"], birth_year=1950, death_year=1972, provinces={"ninh-binh"}, units={"e24"})
        b = Profile(names=["nguyen van an"], birth_year=1951, death_year=1972, provinces={"ninh-binh"}, units={"e24"})
        s, _ = score(a, b)
        self.assertGreater(s, 85)

    def test_name_only_capped_by_coverage(self):
        s, _ = score(Profile(names=["nguyen van an"]), Profile(names=["nguyen van an"]))
        self.assertLess(s, 80)

    def test_different_names_capped(self):
        a = Profile(names=["nguyen van an"], birth_year=1950, provinces={"ninh-binh"})
        b = Profile(names=["tran thi binh"], birth_year=1950, provinces={"ninh-binh"})
        s, _ = score(a, b)
        self.assertLessEqual(s, 40)

    def test_conflicting_province_penalised(self):
        a = Profile(names=["le van tam"], birth_year=1948, provinces={"nghe-an"})
        b = Profile(names=["le van tam"], birth_year=1948, provinces={"ca-mau"})
        c = Profile(names=["le van tam"], birth_year=1948, provinces={"nghe-an"})
        self.assertLess(score(a, b)[0], score(a, c)[0])

    def test_missing_name_zero(self):
        self.assertEqual(score(Profile(birth_year=1950), Profile(names=["a b"], birth_year=1950))[0], 0)

    def test_same_new_province_different_old_province(self):
        base = dict(names=["nguyen van ty"], death_year=1970)
        thai_binh = Profile(**base, provinces={"hung-yen"}, old_provinces={"thai binh"})
        hung_yen = Profile(**base, provinces={"hung-yen"}, old_provinces={"hung yen"})
        thai_binh2 = Profile(**base, provinces={"hung-yen"}, old_provinces={"thai binh"})
        self.assertLess(score(thai_binh, hung_yen)[0], score(thai_binh, thai_binh2)[0] - 15)

    def test_historic_province_matches_member(self):
        hnn = Profile(names=["tran van a"], death_year=1972, provinces={"ninh-binh"},
                      old_provinces={"ha nam", "nam dinh", "ninh binh"})
        nd = Profile(names=["tran van a"], death_year=1972, provinces={"ninh-binh"}, old_provinces={"nam dinh"})
        self.assertEqual(score(hnn, nd)[1]["fields"]["province"], 1.0)
