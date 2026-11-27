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

    def test_vietnamese_name_structure(self):
        from matching.scoring import _one_name_sim
        self.assertGreaterEqual(_one_name_sim("bui van neo", "bui van neo"), 0.99)
        self.assertGreaterEqual(_one_name_sim("nguyen van an", "nguyen an"), 0.85)
        self.assertLessEqual(_one_name_sim("nguyen dinh ho", "nguyen khac dinh"), 0.5)   # khác tên chính
        self.assertLessEqual(_one_name_sim("thai dinh phuong", "dinh thi ngoc phuong"), 0.65)  # khác họ
        self.assertLessEqual(_one_name_sim("trinh van quynh", "trinh van luan"), 0.5)

    def test_cemetery_generic_words_ignored(self):
        from matching.scoring import _cemetery_sim
        self.assertLess(_cemetery_sim("nghia trang 211", "nghia trang liet si quoc gia truong son"), 0.5)
        self.assertGreater(_cemetery_sim("nghia trang truong son", "ntls quoc gia truong son"), 0.9)

    def test_given_name_must_match_exactly(self):
        from matching.scoring import _one_name_sim
        self.assertLessEqual(_one_name_sim("nguyen dinh ho", "nguyen van tho"), 0.5)
        self.assertLessEqual(_one_name_sim("nguyen dinh ho", "nguyen van hao"), 0.5)
        # Luật M25: cùng họ, cùng tên, cả hai ghi tên đệm mà khác nhau (Đình / Văn) là người khác
        self.assertLessEqual(_one_name_sim("nguyen dinh ho", "nguyen van ho"), 0.6)
        # Một bên không ghi tên đệm, hoặc tên đệm lồng nhau, thì vẫn gần giống
        self.assertGreaterEqual(_one_name_sim("nguyen ho", "nguyen van ho"), 0.85)
        self.assertGreaterEqual(_one_name_sim("tran van huu nghia", "tran huu nghia"), 0.85)
