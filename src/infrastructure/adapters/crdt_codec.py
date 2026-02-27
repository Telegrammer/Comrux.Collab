import y_py as Y

from domain.ports.crdt_codec import CRDTCodec


class YjsCRDTCodec(CRDTCodec):

    def extract_state_vector(self, snapshot: bytes) -> bytes:
        ydoc = Y.YDoc()
        Y.apply_update(ydoc, snapshot)
        return Y.encode_state_vector(ydoc)

    def compute_delta(
        self,
        current_snapshot: bytes,
        previous_state_vector: bytes,
    ) -> bytes:
        ydoc = Y.YDoc()
        Y.apply_update(ydoc, current_snapshot)
        return Y.encode_state_as_update(ydoc, previous_state_vector)
