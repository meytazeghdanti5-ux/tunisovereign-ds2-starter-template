(
    'Essai réel : python -m agent.voice_demo audio CHEMIN  |  python -m agent.voice_demo texte "phrase" \n'
    '\n'
    'Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi.'
)
import sys
from pathlib import Path

from agent.llm import LLMClient
from agent.speech import SpeechClient
from agent.student_request import handle_student_request

GAP = {"gap_report": {"covered": ["python", "sql"], "missing": ["power_bi"]}}


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) != 3 or argv[1] not in ("audio", "texte"):
        print('Usage : python -m agent.voice_demo audio CHEMIN_FICHIER | texte "phrase"')
        return 2
    llm, stt = LLMClient(), SpeechClient()
    print(f"LLM : {llm.provider} | Transcription : {stt.provider}")
    if argv[1] == "audio":
        path = Path(argv[2])
        if not path.is_file():
            print(f"Fichier introuvable : {path}")
            return 1
        result = handle_student_request(llm, stt, GAP, audio=path.read_bytes(), filename=path.name)
    else:
        result = handle_student_request(llm, stt, GAP, text=argv[2])
    for key in ("input_mode", "transcript", "answer", "source"):
        print(f"{key:11}: {result[key]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))