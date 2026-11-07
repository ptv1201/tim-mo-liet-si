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
