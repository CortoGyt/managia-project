import tiktoken
from mistral_common.tokens.tokenizers.mistral import MistralTokenizer

class TokenCounter:
    @staticmethod
    def count_openai(text: str, model_id: str) -> int:
        try:
            encoding = tiktoken.encoding_for_model(model_id)
        except KeyError:
            encoding = tiktoken.get_encoding("cl100k_base")
        return len(encoding.encode(text))

    @staticmethod
    def count_mistral(text: str, model_id: str) -> int:
        # Mistral fournit souvent des tokenizers officiels via mistral-common
        try:
            tokenizer = MistralTokenizer.v3() # Version standard pour les modèles récents
            tokenized = tokenizer.encode_chat_completion_request(text) # Simplifié pour l'exemple
            return len(tokenized.tokens)
        except:
            # Fallback sur tiktoken (très proche pour Mistral)
            return len(tiktoken.get_encoding("cl100k_base").encode(text))

    @classmethod
    def get_tokens(cls, text: str, provider: str, model_id: str) -> int:
        print(f"DEBUG: Calcul tokens pour {provider} - {model_id}")
        if not text:
            return 0
            
        provider = provider.lower()
        
        if "openai" in provider:
            return cls.count_openai(text, model_id)
        elif "mistral" in provider:
            return cls.count_mistral(text, model_id)
        elif "google" in provider or "gemini" in provider:
            # Google utilise un système différent, tiktoken est une approximation correcte 
            # à défaut d'importer le lourd SDK Google
            return cls.count_openai(text, "gpt-4") 
        
        # Fallback universel
        return cls.count_openai(text, "gpt-4")