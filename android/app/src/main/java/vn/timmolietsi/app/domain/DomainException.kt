package vn.timmolietsi.app.domain

/** Lỗi nghiệp vụ trả về cho tầng presentation, đã có thông điệp tiếng Việt cho người dùng. */
open class DomainException(message: String, val kind: Kind = Kind.SERVER) : Exception(message) {
    enum class Kind { NETWORK, UNAUTHORIZED, FORBIDDEN, VALIDATION, SERVER }
}

class ValidationException(message: String) : DomainException(message, Kind.VALIDATION)
