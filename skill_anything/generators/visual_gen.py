"""Visual generator — create concept map images via image generation API."""

from __future__ import annotations

import logging

from skill_anything.models import GlossaryEntry, KnowledgeChunk

log = logging.getLogger(__name__)


class VisualGenerator:
    """Generate a visual concept map (image API or deterministic Mermaid diagram)."""

    def generate(
        self,
        title: str,
        key_concepts: list[str],
        chunks: list[KnowledgeChunk],
        *,
        output_path: str,
    ) -> str | None:
        """Generate a concept map image and save to output_path.

        Returns the file path on success, None when no image API is configured
        or generation fails.
        """
        prompt = self._build_prompt(title, key_concepts, chunks)

        try:
            from skill_anything.llm import generate_image, image_generation_available

            if not image_generation_available():
                log.debug("Skipping image concept map: text-only or unconfigured image backend")
                return None

            result = generate_image(prompt, output_path=output_path)
            if result:
                log.info("Generated concept map: %s", result)
            return result
        except Exception as e:
            log.warning("Visual generation failed: %s", e)
            return None

    @staticmethod
    def generate_mermaid(
        title: str,
        key_concepts: list[str],
        glossary: list[GlossaryEntry] | None = None,
    ) -> str:
        """Build a deterministic, zero-cost Mermaid ``flowchart TD`` concept map.

        Provides a crisp visual diagram automatically when using text-only APIs
        such as DeepSeek, Moonshot, or local Ollama models.
        """
        if not key_concepts:
            return ""

        def _label(text: str, limit: int = 44) -> str:
            cleaned = " ".join(text.replace('"', "'").replace("[", "(").replace("]", ")").split())
            return cleaned[:limit] + ("..." if len(cleaned) > limit else "")

        root = _label(title or "Study Pack", 48)
        lines = ["```mermaid", "flowchart TD", f'    ROOT["{root}"]']

        concept_nodes: list[tuple[str, str]] = []
        for idx, concept in enumerate(key_concepts[:10], 1):
            head = concept.split(":", 1)[0].split("：", 1)[0].strip().strip("*")
            label = _label(head or concept)
            node_id = f"C{idx}"
            lines.append(f'    ROOT --> {node_id}["{label}"]')
            concept_nodes.append((node_id, label.lower()))

        # Link up to 6 glossary terms that reference or match a concept node.
        if glossary:
            added_links = 0
            for g_idx, entry in enumerate(glossary[:12], 1):
                if added_links >= 6:
                    break
                term_label = _label(entry.term, 32)
                g_id = f"G{g_idx}"
                rel_haystack = " ".join(entry.related_terms).lower() + " " + entry.definition.lower()
                parent = next(
                    (cid for cid, clabel in concept_nodes if clabel and (clabel in rel_haystack or entry.term.lower() in clabel)),
                    None,
                )
                if parent and term_label.lower() not in {lbl for _, lbl in concept_nodes}:
                    lines.append(f'    {parent} -.-> {g_id}("{term_label}")')
                    added_links += 1

        lines.append("```")
        return "\n".join(lines)

    @staticmethod
    def _build_prompt(
        title: str,
        key_concepts: list[str],
        chunks: list[KnowledgeChunk],
    ) -> str:
        concept_names = []
        for c in key_concepts[:8]:
            name = c.split(":")[0].strip() if ":" in c else c.strip()
            concept_names.append(name)

        concepts_str = ", ".join(concept_names) if concept_names else "key topics"

        return (
            f"A clean, professional concept map diagram for the topic '{title}'. "
            f"The diagram should show the relationships between these key concepts: "
            f"{concepts_str}. "
            f"Use a modern, minimal design with a white background. "
            f"Draw nodes as rounded rectangles with clear labels, connected by "
            f"arrows showing relationships. Use a consistent color palette "
            f"(blues, teals, and grays). The layout should flow from top to bottom "
            f"or left to right. No decorative elements — purely informational. "
            f"Text must be legible and in English."
        )
