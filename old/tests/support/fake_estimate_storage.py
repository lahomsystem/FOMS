"""견적서 푸쉬용 fake 스토리지 — upload_file + get_download_url + delete_file 을 모두 지원한다."""


class FakeEstimateStorage:
    def __init__(self):
        self.uploaded = []
        self.deleted = []

    def upload_file(self, file_obj, filename, folder="uploads"):
        data = file_obj.read()
        self.uploaded.append({"filename": filename, "folder": folder, "size": len(data)})
        return {
            "success": True,
            "key": f"{folder}/{filename}",
            "url": f"https://cdn.example.com/{folder}/{filename}",
            "filename": filename,
        }

    def get_download_url(self, storage_key, expires_in=3600):
        return f"https://cdn.example.com/{storage_key}?e={expires_in}"

    def delete_file(self, storage_key):
        self.deleted.append(storage_key)
        return True
