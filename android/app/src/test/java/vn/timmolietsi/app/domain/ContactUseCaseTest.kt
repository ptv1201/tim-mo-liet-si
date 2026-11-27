package vn.timmolietsi.app.domain

import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import vn.timmolietsi.app.domain.model.ContactRequest
import vn.timmolietsi.app.domain.model.ContactTarget
import vn.timmolietsi.app.domain.model.ContactTargetType
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.QuickPostPreview
import vn.timmolietsi.app.domain.repository.ContactRepository
import vn.timmolietsi.app.domain.repository.QuickPostRepository
import vn.timmolietsi.app.domain.usecase.QuickPostUseCase
import vn.timmolietsi.app.domain.usecase.SendContactRequestUseCase
import vn.timmolietsi.app.fakes.samplePost

private class FakeContactRepository : ContactRepository {
    val sent = mutableListOf<Triple<ContactTarget, String, String>>()
    var lastKind = ""
    override suspend fun send(target: ContactTarget, message: String, myContact: String, kind: String): ContactRequest {
        sent += Triple(target, message, myContact)
        lastKind = kind
        return ContactRequest(1, "waiting_owner", "", message, target, "", "sent", "", "", kind)
    }
    override suspend fun list(box: String?) = emptyList<ContactRequest>()
    override suspend fun respond(id: Long, accept: Boolean) = throw UnsupportedOperationException()
}

private class FakeQuickPostRepository : QuickPostRepository {
    var parsed = 0
    override suspend fun parse(text: String, kind: PostKind?): QuickPostPreview {
        parsed++
        return QuickPostPreview(PostKind.SEEKING, "t", emptyMap(), emptyList(), emptyList(), emptyList())
    }
    override suspend fun create(text: String, kind: PostKind, contactInfo: String, fields: Map<String, String>) = samplePost()
}

class ContactUseCaseTest {
    private val target = ContactTarget(ContactTargetType.POST, 7, "Mộ LS Trần Văn Bình")

    @Test
    fun `loi nhan qua ngan bi tu choi`() = runTest {
        val repo = FakeContactRepository()
        assertThrows(ValidationException::class.java) { kotlinx.coroutines.runBlocking { SendContactRequestUseCase(repo)(target, "chào", "") } }
        assertEquals(0, repo.sent.size)
    }

    @Test
    fun `khong cho ghi so dien thoai trong loi nhan cong khai`() = runTest {
        val repo = FakeContactRepository()
        assertThrows(ValidationException::class.java) {
            kotlinx.coroutines.runBlocking { SendContactRequestUseCase(repo)(target, "Tôi là cháu, gọi tôi 0912 345 678 nhé", "") }
        }
    }

    @Test
    fun `gui hop le thi cat khoang trang`() = runTest {
        val repo = FakeContactRepository()
        SendContactRequestUseCase(repo)(target, "  Tôi là cháu ruột của liệt sĩ  ", " Zalo 09 ")
        assertEquals("Tôi là cháu ruột của liệt sĩ", repo.sent.single().second)
        assertEquals("Zalo 09", repo.sent.single().third)
    }

    @Test
    fun `nho xac minh gui dung loai yeu cau`() = runTest {
        val repo = FakeContactRepository()
        SendContactRequestUseCase(repo)(target, "Nhờ xác minh mộ bác tôi ở Trường Sơn", "", verify = true)
        assertEquals("verify", repo.lastKind)
    }

    @Test
    fun `dang nhanh can van ban du dai`() = runTest {
        val repo = FakeQuickPostRepository()
        assertThrows(ValidationException::class.java) { kotlinx.coroutines.runBlocking { QuickPostUseCase(repo).preview("tìm mộ", null) } }
        QuickPostUseCase(repo).preview("Gia đình tìm mộ liệt sĩ Nguyễn Văn An, hy sinh 1972", null)
        assertEquals(1, repo.parsed)
    }
}
