# Original060 diagnostic evidence

The three `provider-stage.zip.partNN` files are consecutive, unchanged bytes of the original provider ZIP. Concatenate them in the order recorded in [archive-parts.json](archive-parts.json) into a fresh file, then verify the full SHA256 before extracting. The original archive and all45member byte hashes were independently verified. No recompression or scientific-data transformation occurred.

[byte-analysis.md](byte-analysis.md) and [byte-analysis.json](byte-analysis.json) are the exact acquired independent analysis. The Markdown uses the acquisition worksheet name `operand060-byte-analysis.json`; its byte-identical published sibling is `byte-analysis.json`.

The change is within the composite raw_common helper, which includes native Build and Compound.cast.060did not sample between those two operations. The recorded root mutability change remains rejected by the original source-immutability gate.061is a separate planned contextual comparison, and no rover fit or physical acceptance follows from this collection.
