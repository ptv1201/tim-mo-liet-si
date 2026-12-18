package vn.timmolietsi.app.presentation.post

import vn.timmolietsi.app.domain.model.GraveInfo
import vn.timmolietsi.app.domain.model.MartyrInfo
import vn.timmolietsi.app.domain.model.PendingAttachment
import vn.timmolietsi.app.domain.model.PostDraft
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.repository.PostRepository
import vn.timmolietsi.app.domain.usecase.GetCurrentUserUseCase
import vn.timmolietsi.app.domain.usecase.SavePostUseCase
import vn.timmolietsi.app.presentation.common.MviViewModel

/** Khóa trường của form; giá trị lưu dạng chuỗi để người dùng gõ tự do, chuyển kiểu khi lưu. */
enum class FormField { MARTYR_NAME, ALIASES, BIRTH_YEAR, COMMUNE, DISTRICT, PROVINCE, FATHER, MOTHER, UNIT, RANK, POSITION,
    ENLIST_DATE, DEATH_YEAR, DEATH_DATE, DEATH_PLACE, DEATH_REASON, KNOWN_BURIAL, CEMETERY, GRAVE_LOCATION, INSCRIPTION,
    RELICS, BURIAL_STORY, CONTACT }

data class EditPostState(
    val editId: Long? = null,
    val loaded: Boolean = true,
    val kind: PostKind = PostKind.SEEKING,
    val posterRole: ProviderRole = ProviderRole.RELATIVE,
    val title: String = "",
    val body: String = "",
    val fields: Map<FormField, String> = emptyMap(),
    val saving: Boolean = false,
    val error: String? = null,
    /** Ảnh / file đã chọn trong form, tải lên sau khi lưu bài */
    val attachments: List<PendingAttachment> = emptyList(),
) {
    operator fun get(f: FormField) = fields[f].orEmpty()

    /**
     * Độ đầy đủ của các ô chính, cùng luật với máy chủ (matching.pipeline.form_is_sufficient):
     * có họ tên + ít nhất 2 trong {năm sinh/hy sinh, quê quán, đơn vị, nơi an táng} thì hệ thống so khớp
     * thẳng từ các ô, KHÔNG cần máy đọc lại phần mô tả (không tốn phí gọi AI).
     */
    val completeness: Completeness
        get() {
            val checks = listOf(
                "Họ tên" to this[FormField.MARTYR_NAME].isNotBlank(),
                "Năm sinh/hy sinh" to (this[FormField.BIRTH_YEAR].isNotBlank() || this[FormField.DEATH_YEAR].isNotBlank()),
                "Quê quán" to listOf(FormField.COMMUNE, FormField.DISTRICT, FormField.PROVINCE).any { this[it].isNotBlank() },
                "Đơn vị" to this[FormField.UNIT].isNotBlank(),
                "Nơi an táng" to (this[FormField.CEMETERY].isNotBlank() || this[FormField.KNOWN_BURIAL].isNotBlank()),
            )
            val others = checks.drop(1).count { it.second }
            return Completeness(
                filled = checks.count { it.second }, total = checks.size,
                missing = checks.filterNot { it.second }.map { it.first },
                sufficient = checks[0].second && others >= 2,
            )
        }
}

data class Completeness(val filled: Int, val total: Int, val missing: List<String>, val sufficient: Boolean)

sealed interface EditPostAction {
    data class Init(val editId: Long?) : EditPostAction
    data class Kind(val v: PostKind) : EditPostAction
    data class Role(val v: ProviderRole) : EditPostAction
    data class Title(val v: String) : EditPostAction
    data class Body(val v: String) : EditPostAction
    data class Set(val f: FormField, val v: String) : EditPostAction
    data class AddAttachments(val items: List<PendingAttachment>) : EditPostAction
    data class RemoveAttachment(val index: Int) : EditPostAction
    data object Save : EditPostAction
}

sealed interface EditPostEffect {
    data class Saved(val id: Long, val pendingReview: Boolean, val uploadErrors: List<String> = emptyList()) : EditPostEffect
}

class EditPostViewModel(
    private val posts: PostRepository,
    private val savePost: SavePostUseCase,
    private val currentUser: GetCurrentUserUseCase,
) : MviViewModel<EditPostState, EditPostAction, EditPostEffect>(EditPostState()) {

    private var initialized = false

    override fun onAction(action: EditPostAction) {
        when (action) {
            is EditPostAction.Init -> init(action.editId)
            is EditPostAction.Kind -> setState { copy(kind = action.v) }
            is EditPostAction.Role -> setState { copy(posterRole = action.v) }
            is EditPostAction.Title -> setState { copy(title = action.v) }
            is EditPostAction.Body -> setState { copy(body = action.v) }
            is EditPostAction.Set -> setState { copy(fields = fields + (action.f to action.v)) }
            is EditPostAction.AddAttachments -> setState { copy(attachments = (attachments + action.items).distinct()) }
            is EditPostAction.RemoveAttachment -> setState {
                copy(attachments = attachments.filterIndexed { i, _ -> i != action.index })
            }
            EditPostAction.Save -> save()
        }
    }

    private fun init(editId: Long?) {
        if (initialized) return
        initialized = true
        if (editId == null) {
            // Mặc định vai trò người đăng = vai trò trong hồ sơ
            launch { val me = currentUser(); setState { copy(posterRole = me.role) } }
            return
        }
        setState { copy(editId = editId, loaded = false) }
        launch(onError = { e -> setState { copy(error = e.message) } }) {
            val p = posts.post(editId)
            val m = p.martyr
            setState {
                copy(
                    loaded = true, kind = p.kind, posterRole = p.posterRole ?: posterRole, title = p.title, body = p.body,
                    fields = mapOf(
                        FormField.MARTYR_NAME to m.name, FormField.ALIASES to m.aliases,
                        FormField.BIRTH_YEAR to (m.birthYear?.toString() ?: ""), FormField.COMMUNE to m.commune,
                        FormField.DISTRICT to m.district, FormField.PROVINCE to m.province, FormField.FATHER to m.fatherName,
                        FormField.MOTHER to m.motherName, FormField.UNIT to m.unit, FormField.RANK to m.rank,
                        FormField.POSITION to m.position, FormField.ENLIST_DATE to m.enlistDate.ifBlank { m.enlistYear?.toString() ?: "" },
                        FormField.DEATH_YEAR to (m.deathYear?.toString() ?: ""), FormField.DEATH_DATE to m.deathDate,
                        FormField.DEATH_PLACE to m.deathPlace, FormField.DEATH_REASON to m.deathReason,
                        FormField.KNOWN_BURIAL to m.knownBurial, FormField.CEMETERY to p.grave.cemetery,
                        FormField.GRAVE_LOCATION to p.grave.location, FormField.INSCRIPTION to p.grave.inscription,
                        FormField.RELICS to p.relics, FormField.BURIAL_STORY to p.burialStory,
                    ),
                )
            }
        }
    }

    /** Chuyển state của form thành [PostDraft] (domain). Năm nhập ngũ lấy từ 4 chữ số đầu tiên hợp lệ. */
    fun toDraft(s: EditPostState = currentState): PostDraft {
        fun year(f: FormField) = s[f].trim().takeIf { it.isNotEmpty() }?.toIntOrNull()
        val enlistYear = Regex("(18|19|20)\\d\\d").find(s[FormField.ENLIST_DATE])?.value?.toInt()
        return PostDraft(
            kind = s.kind, posterRole = s.posterRole, title = s.title, body = s.body,
            martyr = MartyrInfo(
                name = s[FormField.MARTYR_NAME].trim(), aliases = s[FormField.ALIASES].trim(), birthYear = year(FormField.BIRTH_YEAR),
                commune = s[FormField.COMMUNE].trim(), district = s[FormField.DISTRICT].trim(), province = s[FormField.PROVINCE].trim(),
                fatherName = s[FormField.FATHER].trim(), motherName = s[FormField.MOTHER].trim(), unit = s[FormField.UNIT].trim(),
                rank = s[FormField.RANK].trim(), position = s[FormField.POSITION].trim(),
                enlistDate = s[FormField.ENLIST_DATE].trim(), enlistYear = enlistYear,
                deathYear = year(FormField.DEATH_YEAR), deathDate = s[FormField.DEATH_DATE].trim(),
                deathPlace = s[FormField.DEATH_PLACE].trim(), deathReason = s[FormField.DEATH_REASON].trim(),
                knownBurial = s[FormField.KNOWN_BURIAL].trim(),
            ),
            grave = GraveInfo(s[FormField.CEMETERY].trim(), s[FormField.GRAVE_LOCATION].trim(), s[FormField.INSCRIPTION].trim()),
            relics = s[FormField.RELICS].trim(), burialStory = s[FormField.BURIAL_STORY].trim(),
            contactInfo = s[FormField.CONTACT].trim(),
        )
    }

    private fun save() {
        val s = currentState
        val bad = listOf(FormField.BIRTH_YEAR, FormField.DEATH_YEAR).firstOrNull { s[it].isNotBlank() && s[it].trim().toIntOrNull() == null }
        if (bad != null) { setState { copy(error = "Năm phải là số, ví dụ 1972.") }; return }
        setState { copy(saving = true, error = null) }
        launch(onError = { e -> setState { copy(saving = false, error = e.message) } }) {
            val saved = savePost(s.editId, toDraft(s))
            // Bài đã lưu rồi mới tải ảnh/file: lỗi tải một file không làm mất bài
            val errors = uploadAttachments(posts, saved.id, s.attachments)
            setState { copy(saving = false, attachments = emptyList()) }
            emit(EditPostEffect.Saved(saved.id, saved.reviewStatus != vn.timmolietsi.app.domain.model.ReviewStatus.APPROVED,
                errors))
        }
    }
}
