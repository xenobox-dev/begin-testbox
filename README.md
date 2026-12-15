# begin-testbox

XenoBox 테스트박스를 시작하는 GitHub Action이에요. XenoBox Mac(`runs-on: xenobox-macos-latest`)에서 도는 잡 안에서 XenoBox에 이 실행을 알리고, SSH 공개 키를 넣고, 바깥으로 나가는 터널과 30초마다 보내는 신호를 띄워요. 그 뒤 내 컴퓨터(Windows, Linux, macOS 어디든)에서 `box testbox run` 으로 같은 Mac에 명령을 보내 iOS 빌드와 시뮬레이터 테스트를 돌릴 수 있어요. 잡을 붙잡아 두는 일은 짝이 되는 [run-testbox](https://github.com/xenobox-dev/run-testbox)가 해요.

## 입력값

| 이름 | 필수 | 기본값 | 설명 |
| --- | --- | --- | --- |
| `testbox_id` | 아니요 | `''` | 테스트박스 세션 ID. `box testbox warmup` 이 `workflow_dispatch` 입력으로 넘겨요. 비어 있으면 확인 모드로, 설정 단계만 점검하고 세션은 시작하지 않아요 |
| `api_url` | 아니요 | `''`(https://api.xenobox.dev) | XenoBox API 주소를 바꿀 때만 써요 |

잡에는 `permissions: id-token: write` 가 있어야 해요. 어느 실행인지 GitHub OIDC 토큰으로 XenoBox에 증명하기 때문이에요. XenoBox Mac이 아닌 러너에서는 경고만 남기고 설정 단계를 건너뛰어요.

## 예시 워크플로

`.github/workflows/xenobox-testbox.yml` 을 기본 브랜치(main)에 올려요. 콘솔 [xenobox.dev/usage](https://xenobox.dev/usage)의 box 탭에도 같은 내용이 있어요.

```yaml
on:
  workflow_dispatch:
    inputs:
      testbox_id:
        required: false
permissions:
  contents: read
  id-token: write
jobs:
  test:
    runs-on: xenobox-macos-latest
    steps:
      - uses: actions/checkout@v4
      - uses: xenobox-dev/begin-testbox@v1
        with:
          testbox_id: ${{ inputs.testbox_id }}
      - if: always()
        uses: xenobox-dev/run-testbox@v1
```

`actions/checkout` 과 `begin-testbox` 사이에 의존성 설치 같은 준비 단계를 넣으면, 테스트박스가 그 상태에서 열려요.

## 쓰는 순서

1. [xenobox.dev](https://xenobox.dev)에 GitHub로 로그인하고 저장소 주인에 맞는 앱을 설치해요. 개인 계정은 [XenoBox Personal](https://github.com/apps/xenoci-with-personal/installations/new), GitHub 조직은 [xenobox.dev](https://github.com/apps/xenobox-dev/installations/new) 앱이에요.
2. [사용량 페이지](https://xenobox.dev/usage)에서 잔액을 $5부터 충전해요. 국내 카드로 선불 충전하고, 무료 크레딧과 자동 결제는 없어요.
3. 위 워크플로를 기본 브랜치에 올려요. box CLI가 있으면 `box testbox init --pr` 이 PR을 열어 줘요.
4. 내 컴퓨터에서 테스트박스를 띄우고 명령을 보내요.

   ```bash
   curl -fsSL https://xenobox.dev/install.sh | sh   # Windows: irm https://xenobox.dev/install.ps1 | iex
   box testbox warmup
   box testbox run --id <testbox id> "xcodebuild -scheme App -destination 'platform=iOS Simulator,name=iPhone 16' test"
   ```

Mac 시간은 잡이 실제로 돈 초만큼 분당 $0.025로 잔액에서 나가요([요금](https://docs.xenobox.dev/reference/pricing)). 아무 연결이 없으면 유휴 시간(기본 30분)이 지나 잡이 스스로 끝나요.

## English

Starts a XenoBox testbox inside a job on `runs-on: xenobox-macos-latest`: phones home with the run's OIDC token, installs the SSH key, opens the outbound tunnel and starts the heartbeat. Inputs: `testbox_id` (empty = validation mode) and `api_url`. Needs `permissions: id-token: write`. Pair it with `xenobox-dev/run-testbox@v1` under `if: always()`.
