package com.auramachina.domain.model

sealed class AuraResult<out T> {
    data class Success<T>(val value: T) : AuraResult<T>()
    data class Failure(val error: Throwable) : AuraResult<Nothing>()
}
