import os
import json
import time
import requests

import google.generativeai as genai
from dotenv import load_dotenv

from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .agent_config import AGENT_CARD


# =========================
#  CONFIG GEMINI (TOP FILE)
# =========================
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    print("⚠️ ATTENTION : La clé GEMINI_API_KEY est manquante dans le fichier .env")

genai.configure(api_key=api_key)
model = genai.GenerativeModel("gemini-2.5-flash")


# =========================
#  1) DISCOVERY ENDPOINT
# =========================
@require_http_methods(["GET"])
def get_agent_card(request):
    """
    Endpoint de Découverte : Permet aux autres de lire notre Agent Card.
    """
    return JsonResponse(AGENT_CARD)


# =========================
#  2) TASK ENDPOINT (GEMINI)
# =========================
@csrf_exempt
@require_http_methods(["POST"])
def handle_task(request):
    """
    Endpoint de Tâche : Reçoit le message A2A, appelle Gemini, et renvoie un résumé.
    """
    try:
        data = json.loads(request.body)

        payload = data.get("payload", {})
        content_to_process = payload.get("content")

        task_id = data.get("task_id")
        sender_id = data.get("sender_agent_id")

        if not content_to_process:
            return JsonResponse({"error": "Le champ 'content' est manquant dans le payload"}, status=400)

        # Si la clé manque, on évite crash
        if not api_key:
            return JsonResponse({"error": "Clé GEMINI_API_KEY manquante (.env)"}, status=500)

        print(f"🤖 Traitement Gemini pour la tâche {task_id} (Reçu de {sender_id})...")

        # Appel Gemini
        try:
            prompt = (
                "Tu es un expert en synthèse. "
                "Résume ce texte en français de manière concise :\n\n"
                f"{content_to_process}"
            )
            response_ai = model.generate_content(prompt)
            summary = response_ai.text

        except Exception as e:
            return JsonResponse({"error": f"Erreur Gemini: {str(e)}"}, status=500)

        response_data = {
            "task_id": task_id,
            "status": "completed",
            "result": summary,
            "metadata": {
                "processor": "Gemini-2.5-Flash",
                "original_length": len(content_to_process)
            }
        }
        return JsonResponse(response_data)

    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)
    except Exception as e:
        return JsonResponse({"error": f"Erreur serveur: {str(e)}"}, status=500)


# =========================
#  3) WEB INTERFACE CLIENT
# =========================
def interface_client(request):
    summary = None
    original_text = ""

    if request.method == "POST":
        original_text = request.POST.get("text_input")

        a2a_message = {
            "task_id": "web-req-001",
            "sender_agent_id": "web-interface",
            "payload": {"content": original_text}
        }

        api_url = "http://127.0.0.1:8000/api/agent/tasks/"

        try:
            response = requests.post(api_url, json=a2a_message)
            if response.status_code == 200:
                summary = response.json().get("result")
            else:
                summary = "Erreur de l'agent : " + response.text
        except Exception as e:
            summary = f"Erreur de connexion : {str(e)}"

    return render(request, "summarizer_agent/interface.html", {
        "summary": summary,
        "original_text": original_text
    })
