class StorageKeys:
    """Единое место для формирования ключей Redis и S3."""

    # ── Redis ────────────────────────────────────────────────

    @staticmethod
    def redis(doc_id: str, field: str) -> str:
        return f"doc:{doc_id}:{field}"

    # ── S3 (group_id в префиксе для каскадного удаления) ────

    @staticmethod
    def s3_doc_prefix(group_id: str, doc_id: str) -> str:
        """Префикс одного документа."""
        return f"{group_id}/{doc_id}"

    @staticmethod
    def s3_group_prefix(group_id: str) -> str:
        """Префикс группы — удалить = каскад."""
        return f"{group_id}/"

    @staticmethod
    def s3_current(group_id: str, doc_id: str) -> str:
        return f"{group_id}/{doc_id}/current.bin"

    @staticmethod
    def s3_current_meta(group_id: str, doc_id: str) -> str:
        return f"{group_id}/{doc_id}/current.json"

    @staticmethod
    def s3_latest(group_id: str, doc_id: str) -> str:
        return f"{group_id}/{doc_id}/latest.snapshot"

    @staticmethod
    def s3_version_prefix(group_id: str, doc_id: str, version_id: str) -> str:
        return f"{group_id}/{doc_id}/versions/{version_id}"

    @staticmethod
    def s3_version_snapshot(group_id: str, doc_id: str, version_id: str) -> str:
        return f"{StorageKeys.s3_version_prefix(group_id, doc_id, version_id)}/snapshot.bin"

    @staticmethod
    def s3_version_delta(group_id: str, doc_id: str, version_id: str) -> str:
        return f"{StorageKeys.s3_version_prefix(group_id, doc_id, version_id)}/delta.bin"

    @staticmethod
    def s3_version_state_vector(group_id: str, doc_id: str, version_id: str) -> str:
        return f"{StorageKeys.s3_version_prefix(group_id, doc_id, version_id)}/state_vector.bin"

    @staticmethod
    def s3_version_meta(group_id: str, doc_id: str, version_id: str) -> str:
        return f"{StorageKeys.s3_version_prefix(group_id, doc_id, version_id)}/meta.json"

    @staticmethod
    def s3_versions_prefix(group_id: str, doc_id: str) -> str:
        return f"{group_id}/{doc_id}/versions/"
