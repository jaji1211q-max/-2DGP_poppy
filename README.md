# 2D Game Project

게임 프로젝트의 기본 실행 구조입니다. 게임 콘텐츠를 새로 구성할 수 있도록
Pico2D 프레임워크와 빈 게임 월드만 유지합니다.

## 실행 방법

Python 환경을 준비한 다음 저장소 루트에서 의존성을 설치하고 게임을 실행합니다.

```powershell
python -m pip install -r requirements.txt
python main.py
```

`main.py`가 `GameWorld`를 프레임워크에 전달합니다. `gameframework.py`는
Pico2D 창, 입력 이벤트, 업데이트/그리기 루프와 종료 처리를 맡고,
`gameworld.py`는 게임 월드의 초기화·입력·업데이트·그리기·정리 메서드를
제공합니다. 새 게임 동작은 `gameworld.py` 또는 새 모듈에 구현하면 됩니다.
