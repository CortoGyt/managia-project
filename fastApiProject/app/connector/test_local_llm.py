from app.connector.local_llm import LocalLLM

if __name__ == "__main__":
    llm = LocalLLM()

    response = llm.chat(
        question="Explique ce qu’est un agent conversationnel",
        history=""
    )

    print("\n=== RÉPONSE DU MODÈLE ===\n")
    print(response)
