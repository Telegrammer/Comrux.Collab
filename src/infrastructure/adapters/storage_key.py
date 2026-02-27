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
    def s3_latest(group_id: str, doc_id: str) -> str:
        return f"{group_id}/{doc_id}/latest.snapshot"

    @staticmethod
    def s3_version_prefix(group_id: str, doc_id: str, version: int) -> str:
        return f"{group_id}/{doc_id}/versions/{version}"

    @staticmethod
    def s3_versions_prefix(group_id: str, doc_id: str) -> str:
        return f"{group_id}/{doc_id}/versions/"
