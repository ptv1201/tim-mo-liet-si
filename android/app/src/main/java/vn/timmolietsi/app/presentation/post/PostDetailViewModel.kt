package vn.timmolietsi.app.presentation.post

import vn.timmolietsi.app.domain.model.Comment
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.repository.PostRepository
import vn.timmolietsi.app.presentation.common.MviViewModel

data class PostDetailState(
    val post: Post? = null,
    val comments: List<Comment> = emptyList(),
    val draftComment: String = "",
    val replyTo: Comment? = null,
    val error: String? = null,
    val sending: Boolean = false,
)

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
    data class UploadImage(val bytes: ByteArray, val mime: String) : PostDetailAction
}

sealed interface PostDetailEffect {
    data class Toast(val msg: String) : PostDetailEffect
    data object Close : PostDetailEffect
}

class PostDetailViewModel(private val posts: PostRepository) :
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
    }
}
