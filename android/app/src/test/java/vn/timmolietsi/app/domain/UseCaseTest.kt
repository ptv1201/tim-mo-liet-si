package vn.timmolietsi.app.domain

import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import vn.timmolietsi.app.domain.model.GraveInfo
import vn.timmolietsi.app.domain.model.MartyrInfo
import vn.timmolietsi.app.domain.model.PostDraft
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.model.UserAction
import vn.timmolietsi.app.domain.usecase.ManageUserUseCase
import vn.timmolietsi.app.domain.usecase.RegisterUseCase
import vn.timmolietsi.app.domain.usecase.ReviewPostUseCase
import vn.timmolietsi.app.domain.usecase.SavePostUseCase
import vn.timmolietsi.app.fakes.FakeAdminRepository
import vn.timmolietsi.app.fakes.FakeAuthRepository
import vn.timmolietsi.app.fakes.FakeModerationRepository
import vn.timmolietsi.app.fakes.FakePostRepository

class UseCaseTest {
    private val savePost = SavePostUseCase(FakePostRepository())

    @Test
    fun `bai tim mo chi can tieu de va ho ten`() {
        savePost.validate(PostDraft(title = "Tìm bác An", martyr = MartyrInfo(name = "Nguyễn Văn An")))
    }

    @Test
    fun `thieu tieu de bi tu choi`() {
        assertThrows(ValidationException::class.java) { savePost.validate(PostDraft(martyr = MartyrInfo(name = "A"))) }
    }

    @Test
    fun `chi co loi ke van hop le`() {
        savePost.validate(PostDraft(title = "Lời kể của đồng đội", burialStory = "Chôn gần nhà thờ La Vang, xếp đá lên trên"))
    }

    @Test
    fun `bai cung cap thong tin can noi an tang hoac loi ke`() {
        val d = PostDraft(kind = PostKind.PROVIDING, title = "Mộ", martyr = MartyrInfo(name = "Lê Văn Tâm"))
        assertThrows(ValidationException::class.java) { savePost.validate(d) }
        savePost.validate(d.copy(grave = GraveInfo(cemetery = "Nghĩa trang Trường Sơn")))
    }

    @Test
    fun `nam hy sinh truoc nam sinh bi tu choi`() {
        val d = PostDraft(title = "t", martyr = MartyrInfo(name = "A", birthYear = 1950, deathYear = 1945))
        val e = assertThrows(ValidationException::class.java) { savePost.validate(d) }
        assertTrue(e.message!!.contains("trước năm sinh"))
    }

    @Test
    fun `dang ky can dong y dieu khoan va mat khau du dai`() = runTest {
        val auth = FakeAuthRepository()
        val register = RegisterUseCase(auth)
        assertThrows(ValidationException::class.java) {
            kotlinx.coroutines.runBlocking { register("a@x.vn", "ngan", "A", ProviderRole.VETERAN, true) }
        }
        assertThrows(ValidationException::class.java) {
            kotlinx.coroutines.runBlocking { register("a@x.vn", "matkhau-dai", "A", ProviderRole.VETERAN, false) }
        }
        register("  A@X.VN ", "matkhau-dai", "A", ProviderRole.VETERAN, true)
        assertEquals("a@x.vn", auth.registeredEmail)
        assertEquals(ProviderRole.VETERAN, auth.registeredRole)
    }

    @Test
    fun `tu choi bai phai co ly do`() = runTest {
        val review = ReviewPostUseCase(FakeModerationRepository())
        assertThrows(ValidationException::class.java) { kotlinx.coroutines.runBlocking { review(1, approve = false, note = " ") } }
        review(1, approve = true, note = "")
    }

    @Test
    fun `khoa tai khoan phai co ly do`() = runTest {
        val manage = ManageUserUseCase(FakeAdminRepository())
        assertThrows(ValidationException::class.java) { kotlinx.coroutines.runBlocking { manage(5, UserAction.LOCK, "") } }
        assertEquals(false, manage(5, UserAction.LOCK, "spam").isActive)
    }
}
