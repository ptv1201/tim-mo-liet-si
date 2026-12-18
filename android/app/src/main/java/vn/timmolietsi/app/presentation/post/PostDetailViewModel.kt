package vn.timmolietsi.app.presentation.post

import vn.timmolietsi.app.domain.model.Comment
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.ReviewStatus
import vn.timmolietsi.app.domain.model.SystemRole
import vn.timmolietsi.app.domain.repository.ModerationRepository
import vn.timmolietsi.app.domain.repository.PostRepository
import vn.timmolietsi.app.domain.usecase.GetCurrentUserUseCase
import vn.timmolietsi.app.presentation.common.MviViewModel

data class PostDetailState(
    val post: Post? = null,
    val comments: List<Comment> = emptyList(),
    val draftComment: String = "",
    val replyTo: Comment? = null,
    val error: String? = null,
    val sending: Boolean = false,
    val role: SystemRole = SystemRole.USER,
) {
    /** Quản trị viên xóa được mọi bài; kiểm duyệt viên chỉ bài chưa duyệt / đã trả về (bài công khai thì Ẩn). */
    val canModDelete get() = post?.let { p -> !p.isOwner &&
        (role.canAdminister || (role.canModerate && p.reviewStatus != ReviewStatus.APPROVED)) } ?: false
}

sealed interface PostDetailAction {
    data class Load(val id: Long) : PostDetailAction
    data class CommentText(val v: String) : PostDetailAction
    data class ReplyTo(val c: Comment?) : PostDetailAction
    data object SendComment : PostDetailAction
    data class ReportPost(val reason: String) : PostDetailAction
    data class ReportComment(val id: Long, val reason: String) : PostDetailAction
    data class BlockAuthor(val userId: Long) : PostDetailAction
    data object MarkResolved : PostDetailAction
    data object Delete : PostDetailAction
    /** Quản trị / kiểm duyệt xóa bài của người khác, kèm lý do gửi người đăng */
    data class ModDelete(val note: String) : PostDetailAction
    data class UploadImage(val bytes: ByteArray, val mime: String) : PostDetailAction
    data class UploadFiles(val items: List<vn.timmolietsi.app.domain.model.PendingAttachment>) : PostDetailAction
    data class RemoveFile(val id: Long) : PostDetailAction
}

sealed interface PostDetailEffect {
    data class Toast(val msg: String) : PostDetailEffect
    data object Close : PostDetailEffect
}

class PostDetailViewModel(
    private val posts: PostRepository,
    private val moderation: ModerationRepository? = null,
    private val currentUser: GetCurrentUserUseCase? = null,
) :
    MviViewModel<PostDetailState, PostDetailAction, PostDetailEffect>(PostDetailState()) {

    private var postId = 0L
    private val toastError: (vn.timmolietsi.app.domain.DomainException) -> Unit = { e ->
        setState { copy(sending = false) }
        emit(PostDetailEffect.Toast(e.message ?: "Có lỗi xảy ra."))
    }

    override fun onAction(action: PostDetailAction) {
        when (action) {
            is PostDetailAction.Load -> { postId = action.id; reload() }
            is PostDetailAction.CommentText -> setState { copy(draftComment = action.v) }
            is PostDetailAction.ReplyTo -> setState { copy(replyTo = action.c) }
            PostDetailAction.SendComment -> {
                val text = currentState.draftComment.trim()
                if (text.isEmpty()) return
                setState { copy(sending = true) }
                launch(toastError) {
                    posts.addComment(postId, text, currentState.replyTo?.id)
                    val list = posts.comments(postId)
                    setState { copy(draftComment = "", replyTo = null, sending = false, comments = list) }
                }
            }
            is PostDetailAction.ReportPost -> launch(toastError) {
                posts.reportPost(postId, action.reason); emit(PostDetailEffect.Toast("Đã gửi báo cáo tới kiểm duyệt viên."))
            }
            is PostDetailAction.ReportComment -> launch(toastError) {
                posts.reportComment(action.id, action.reason); emit(PostDetailEffect.Toast("Đã gửi báo cáo tới kiểm duyệt viên."))
            }
            is PostDetailAction.BlockAuthor -> launch(toastError) { posts.blockUser(action.userId); emit(PostDetailEffect.Close) }
            PostDetailAction.MarkResolved -> launch(toastError) {
                val p = posts.markResolved(postId)
                setState { copy(post = p) }
                emit(PostDetailEffect.Toast("Đã đánh dấu đã tìm thấy."))
            }
            PostDetailAction.Delete -> launch(toastError) { posts.delete(postId); emit(PostDetailEffect.Close) }
            is PostDetailAction.ModDelete -> launch(toastError) {
                moderation?.deletePost(postId, action.note)
                emit(PostDetailEffect.Toast("Đã xóa bài. Người đăng được báo lý do."))
                emit(PostDetailEffect.Close)
            }
            is PostDetailAction.UploadFiles -> launch(toastError) {
                emit(PostDetailEffect.Toast("Đang tải ${action.items.size} file…"))
                val errors = uploadAttachments(posts, postId, action.items)
                emit(PostDetailEffect.Toast(if (errors.isEmpty()) "Đã đính kèm. Danh sách Excel/CSV sẽ được đọc sau khi bài được duyệt."
                else "Chưa tải được: ${errors.joinToString("; ")}"))
                reload()
            }
            is PostDetailAction.RemoveFile -> launch(toastError) {
                posts.removeFile(postId, action.id)
                emit(PostDetailEffect.Toast("Đã gỡ file."))
                reload()
            }
            is PostDetailAction.UploadImage -> {
                if (action.bytes.size > 8_000_000) { emit(PostDetailEffect.Toast("Ảnh quá lớn (tối đa 8MB).")); return }
                launch(toastError) {
                    emit(PostDetailEffect.Toast("Đang tải ảnh…"))
                    posts.uploadImage(postId, action.bytes, action.mime)
                    reload()
                }
            }
        }
    }

    private fun reload() = launch(onError = { e -> setState { copy(error = e.message) } }) {
        val p = posts.post(postId)
        val list = posts.comments(postId)
        setState { copy(post = p, comments = list, error = null) }
        currentUser?.let { cu -> runCatching { cu().systemRole }.getOrNull()?.let { r -> setState { copy(role = r) } } }
    }
}
