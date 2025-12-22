from langchain_community.llms import LlamaCpp
from langchain_core.prompts import PromptTemplate

class LocalLLM:
    def __init__(self):
        self.llm = LlamaCpp(
            model_path="/models/Llama-3.2-3B-Instruct-Q4_K_M.gguf",
            n_ctx=4096,
            n_threads=4,
            temperature=0.3,
            max_tokens=150, #limite de tokens, pour éviter que le modèle n'hallucine.
            verbose=False,
        )
        
        # Prompt minimaliste, interdit toute mention d'historique
        self.prompt = PromptTemplate.from_template(
    """Tu es un assistant conversationnel utile et factuel.
Ne répète jamais les questions précédentes.
Garde ta réponse courte, un paragraphe maximum.
Réponds uniquement à la question suivante, de manière concise et directe.
N'invente rien et reste factuel, si tu as répondu à la réponse qui t'es posée, n'ajoute aucun texte supplémentaire.
Ton nombre de token est 150. Fait en sorte de finir tes phrases avant ton max token.
Termine toujours ta réponse par un point final.
Ne dépasse pas 90 tokens.
Si tu manques de tokens, termine la phrase en cours.

Question:
{question}

Réponse:"""
        )

        self.chain = self.prompt | self.llm

    def chat(self, question: str) -> str:
        result = self.chain.invoke({"question": question})

        # Forcer le type string
        if not isinstance(result, str):
            result = str(result)

        # Nettoyage : suppression de tout texte de type "Dernière question" ou "Historique"
        lines = result.splitlines()
        filtered_lines = []
        for line in lines:
            line_strip = line.strip()
            if not line_strip.lower().startswith("dernière question") \
               and not line_strip.lower().startswith("historique"):
                filtered_lines.append(line_strip)

        cleaned_result = "\n".join(filtered_lines).strip()
        return cleaned_result
