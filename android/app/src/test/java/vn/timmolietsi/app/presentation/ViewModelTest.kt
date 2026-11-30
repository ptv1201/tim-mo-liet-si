package vn.timmolietsi.app.presentation

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.usecase.GetCurrentUserUseCase
import vn.timmolietsi.app.domain.usecase.LoginUseCase
import vn.timmolietsi.app.domain.usecase.RegisterUseCase
import vn.timmolietsi.app.domain.usecase.ReviewPostUseCase
import vn.timmolietsi.app.domain.usecase.SavePostUseCase
import vn.timmolietsi.app.fakes.FakeAuthRepository
import vn.timmolietsi.app.fakes.FakeModerationRepository
import vn.timmolietsi.app.domain.repository.ListQuery
import vn.timmolietsi.app.presentation.moderation.DateFilter
import vn.timmolietsi.app.fakes.FakePostRepository
import vn.timmolietsi.app.presentation.auth.AuthAction
import vn.timmolietsi.app.presentation.auth.AuthEffect
import vn.timmolietsi.app.presentation.auth.AuthViewModel
import vn.timmolietsi.app.presentation.moderation.ModerationAction
import vn.timmolietsi.app.presentation.moderation.ModerationViewModel
import vn.timmolietsi.app.presentation.post.EditPostAction
import vn.timmolietsi.app.presentation.post.EditPostEffect
import vn.timmolietsi.app.presentation.post.EditPostViewModel
import vn.timmolietsi.app.presentation.post.FormField

@OptIn(ExperimentalCoroutinesApi::class)
class ViewModelTest {
    @Before fun setUp() = Dispatchers.setMain(UnconfinedTestDispatcher())
    @After fun tearDown() = Dispatchers.resetMain()

    private fun authVm(repo: FakeAuthRepository) = AuthViewModel(LoginUseCase(repo), RegisterUseCase(repo), repo)

    @Test
    fun `dang nhap thanh cong phat effect LoggedIn`() = runTest {
        val repo = FakeAuthRepository()
        val vm = authVm(repo)
        vm.onAction(AuthAction.Email("a@x.vn"))
        vm.onAction(AuthAction.Password("matkhau-dai"))
        assertTrue(vm.state.value.canSubmit)
        vm.onAction(AuthAction.Submit)
        assertEquals(AuthEffect.LoggedIn, vm.effects.first())
        assertEquals("a@x.vn", repo.loggedInEmail)
        assertFalse(vm.state.value.loading)
    }

    @Test
    fun `dang nhap sai hien loi trong state`() = runTest {
        val vm = authVm(FakeAuthRepository(failLogin = true))
        vm.onAction(AuthAction.Email("a@x.vn"))
        vm.onAction(AuthAction.Password("sai-mat-khau"))
        vm.onAction(AuthAction.Submit)
        assertEquals("Email hoặc mật khẩu không đúng.", vm.state.value.error)
    }

    @Test
    fun `dang ky can dong y dieu khoan moi bam duoc`() {
        val vm = authVm(FakeAuthRepository())
        vm.onAction(AuthAction.ToggleMode)
        vm.onAction(AuthAction.DisplayName("Ông Bình"))
        vm.onAction(AuthAction.Email("b@x.vn"))
        vm.onAction(AuthAction.Password("matkhau-dai"))
        vm.onAction(AuthAction.Role(ProviderRole.VETERAN))
        assertFalse(vm.state.value.canSubmit)
        vm.onAction(AuthAction.AcceptTerms(true))
        assertTrue(vm.state.value.canSubmit)
    }

    @Test
    fun `form dang bai chuyen thanh draft dung kieu`() = runTest {
        val posts = FakePostRepository()
        val auth = FakeAuthRepository()
        val vm = EditPostViewModel(posts, SavePostUseCase(posts), GetCurrentUserUseCase(auth))
        vm.onAction(EditPostAction.Init(null))
        vm.onAction(EditPostAction.Kind(PostKind.PROVIDING))
        vm.onAction(EditPostAction.Title("Mộ ở Trường Sơn"))
        vm.onAction(EditPostAction.Set(FormField.MARTYR_NAME, " Nguyễn Văn An "))
        vm.onAction(EditPostAction.Set(FormField.BIRTH_YEAR, "1950"))
        vm.onAction(EditPostAction.Set(FormField.ENLIST_DATE, "08/1968"))
        vm.onAction(EditPostAction.Set(FormField.CEMETERY, "Nghĩa trang Trường Sơn"))
        vm.onAction(EditPostAction.Set(FormField.RELICS, "cái tăng"))
        vm.onAction(EditPostAction.Save)
        val effect = vm.effects.first() as EditPostEffect.Saved
        assertTrue(effect.pendingReview)
        val d = posts.created.single()
        assertEquals("Nguyễn Văn An", d.martyr.name)
        assertEquals(1950, d.martyr.birthYear)
        assertEquals(1968, d.martyr.enlistYear)
        assertEquals("cái tăng", d.relics)
        assertNull(vm.state.value.error)
    }

    @Test
    fun `form dang bai bao loi khi thieu noi an tang`() = runTest {
        val posts = FakePostRepository()
        val vm = EditPostViewModel(posts, SavePostUseCase(posts), GetCurrentUserUseCase(FakeAuthRepository()))
        vm.onAction(EditPostAction.Kind(PostKind.PROVIDING))
        vm.onAction(EditPostAction.Title("Mộ"))
        vm.onAction(EditPostAction.Set(FormField.MARTYR_NAME, "A"))
        vm.onAction(EditPostAction.Save)
        assertTrue(vm.state.value.error!!.contains("nghĩa trang"))
        assertTrue(posts.created.isEmpty())
    }

    @Test
    fun `bam quet so khop goi repository va cap nhat trang thai`() = runTest {
        val mod = FakeModerationRepository()
        val vm = ModerationViewModel(mod, ReviewPostUseCase(mod), GetCurrentUserUseCase(FakeAuthRepository()))
        vm.onAction(ModerationAction.RunMatching("quick"))
        assertEquals(1, mod.runs)
        assertEquals("running", vm.state.value.matching?.state)
    }

    @Test
    fun `duyet bai xoa khoi danh sach cho duyet`() = runTest {
        val mod = FakeModerationRepository()
        val vm = ModerationViewModel(mod, ReviewPostUseCase(mod), GetCurrentUserUseCase(FakeAuthRepository()))
        vm.onAction(ModerationAction.Refresh)
        assertEquals(2, vm.state.value.posts.items.size)
        vm.onAction(ModerationAction.ReviewPost(1, approve = true, note = ""))
        assertEquals(listOf(2L), vm.state.value.posts.items.map { it.id })
    }

    @Test
    fun `danh sach cho duyet tai them trang va loc theo ngay`() = runTest {
        val mod = FakeModerationRepository().apply { totalPosts = 25 }
        val vm = ModerationViewModel(mod, ReviewPostUseCase(mod), GetCurrentUserUseCase(FakeAuthRepository()))
        vm.onAction(ModerationAction.Refresh)
        assertEquals(20, vm.state.value.posts.items.size)
        assertTrue(vm.state.value.canLoadMore)
        vm.onAction(ModerationAction.LoadMore)
        assertEquals(25, vm.state.value.posts.items.size)
        assertFalse(vm.state.value.canLoadMore)
        vm.onAction(ModerationAction.DateFilterChanged(DateFilter("Hôm nay", "2026-11-30", "2026-11-30")))
        assertEquals(ListQuery(1, "2026-11-30", "2026-11-30"), mod.queries.last())
        assertEquals(20, vm.state.value.posts.items.size)  // lọc lại thì về trang 1
    }

    @Test
    fun `xoa bai tra ve`() = runTest {
        val mod = FakeModerationRepository()
        val vm = ModerationViewModel(mod, ReviewPostUseCase(mod), GetCurrentUserUseCase(FakeAuthRepository()))
        vm.onAction(ModerationAction.Refresh)
        vm.onAction(ModerationAction.DeletePost(2, "Bài thử"))
        assertEquals(listOf(2L), mod.deleted)
        assertEquals(listOf(1L), vm.state.value.posts.items.map { it.id })
        assertEquals(1, vm.state.value.posts.total)
    }
}
