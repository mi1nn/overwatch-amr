# Overwatch AMR (RC car Chasing AMR)

## 0. 프로젝트 개요

- **목표**: 고정 웹캠이 RC카 위치를 알려주면 TurtleBot4(`/robot6`)가 Nav2로 근처까지 가고, 로봇 카메라로 RC카를 따라간다. 놓치면 제자리에서 돌며 다시 찾는다.
- **주요 기능**
  - 웹캠 PC가 YOLO26n으로 RC카를 찾고, 호모그래피로 map 좌표로 바꿔 토픽으로 보낸다.
  - 로봇은 웹캠 좌표로 Nav2 목표를 만들어 RC카 앞 1.0 m까지 접근한다(APPROACH).
  - 도착하면 OAK-D의 bbox와 depth로 RC카 map 좌표를 계산해 Nav2로 따라간다. 추적 중에도 장애물을 피한다(CHASE).
  - 로봇 카메라에서 3초 넘게 놓치면 마지막으로 본 쪽으로 360° 회전하며 찾는다(SEARCH).
  - 도킹 상태로 시작하면 웹캠에서 RC카가 보일 때까지 기다렸다가 언도킹하고 초기 위치를 자동으로 설정한다.
  - nav2 bringup이 TF 부재로 중단되면 노드들을 직접 configure/activate해서 복구한다.
- **사용 장비**: TurtleBot4 1대(`robot6`), OAK-D 카메라, 2D 라이다, USB 웹캠, RC카, PC 2대(웹캠 PC, 로봇 PC)
- **개발 환경**: ROS 2 Jazzy, Python, Ultralytics 8.4.170
- **주요 기술 스택**: ROS 2, Nav2, AMCL, SLAM 지도, YOLO26n, OpenCV, 호모그래피
- **기간**: 2026.10.03 ~ 2026.10.07 

## 1. 시스템 설계

![AMR 추적 시스템 플로우](docs/images/miniproject%20RC카%20추적%20시스템%20플로우.png)

- 탐지와 좌표 변환은 웹캠 PC, 판단과 주행은 로봇 PC가 맡는다. 호모그래피 파일은 웹캠 PC만 가지면 된다.
- 다른 PC는 H 파일 없이 `/webcam/target_pose/<클래스>`만 구독하면 된다.
- 웹캠 좌표가 4초 넘게 안 오면 새 목표를 보내지 않는다. 진행 중인 Nav2 목표는 유지한다.
- 시각 비교는 수신 시각(`get_clock().now()`)으로 한다. PC마다 시계가 다를 수 있기 때문이다.

### 1.1 통신 인터페이스

```text
Topic   /webcam/image_raw/compressed (CompressedImage)        webcam_publisher → 다른 PC
        /webcam/detections (Detection3DArray)                 webcam_detector → 확인용, frame_id=map
        /webcam/object_markers (MarkerArray)                  webcam_detector → RViz 표시
        /webcam/target_pose/<클래스> (PoseStamped, map)       webcam_detector → rc_car_follower
        /robot6/oakd/rgb/image_raw/compressed                 OAK-D → rc_car_follower, yolo_detector
        /robot6/oakd/stereo/image_raw/compressedDepth         OAK-D → rc_car_follower
        /robot6/scan (LaserScan)                              라이다 → AMCL, rc_car_follower(상태 확인)
        /robot6/cmd_vel (TwistStamped)                        rc_car_follower → 로봇 (제자리 회전)
        /robot6/amcl_pose                                     AMCL → calibrate_webcam
```

- `target_pose`는 해당 클래스가 안 보이면 발행하지 않는다. 끊겨도 1.0초는 마지막 좌표를 유지한다(`hold_sec`).
- `orientation`은 단위값이라 방향 정보가 없다.

### 1.2 네트워크 구성

웹캠 PC와 로봇 PC는 같은 `ROS_DOMAIN_ID`, 같은 map을 쓴다. 로봇 쪽 토픽은 `__ns:=/robot6` 네임스페이스로 구독한다.

### 1.3 노드별 실행

| PC | 노드 | 하는 일 |
| --- | --- | --- |
| 웹캠 PC | `webcam_detector` | 웹캠 영상 → YOLO → 호모그래피 → `/webcam/target_pose/car` 발행 |
| 웹캠 PC | `webcam_publisher` | (선택) 웹캠 영상을 CompressedImage로 발행 |
| 로봇 PC | `rc_car_follower` | 접근·추적·탐색 상태 머신, Nav2 목표 생성, 제자리 회전 |
| 로봇 PC | `yolo_detector` | (확인용) OAK-D 영상에서 RC카 탐지만 한다 |
| 보정용 | `calibrate_webcam`, `calibrate_webcam_v2` | 웹캠 픽셀 → map 호모그래피 보정 |
| 점검용 | `depth_checker`, `depth_checker_mouse`, `depth_check_claude` | OAK-D depth 확인 |

### 1.4 좌표 변환 (호모그래피)

웹캠은 픽셀 좌표만 안다. 그래서 바닥 위 점 여러 개의 `(픽셀, map 좌표)` 쌍으로 H를 구해 `models/webcam_H.npy`에 저장하고, 탐지된 bbox의 하단 중앙을 변환한다.

- 하단 중앙을 쓰는 이유: 바닥에 닿는 점이어야 바닥 평면 호모그래피가 맞는다. 중심을 쓰면 차 높이만큼 밀린다.
- map 좌표는 RViz `Publish Point` 또는 로봇을 그 점에 세워 두고 `/amcl_pose`로 얻는다.
- `calibrate_webcam_v2`는 점별 재투영 오차, RANSAC 인라이어, leave-one-out 오차를 출력하고 CSV로 남긴다. 기존 H는 덮어쓰지 않는다.
- 한계: 바닥 평면 위 좌표만 정확하다.

### 1.5 인식 방식

| 대상 | 방식 | 한계 |
| --- | --- | --- |
| 웹캠의 RC카 | YOLO26n(`models/my_best26n.pt`)이 `car`를 찾고(conf 0.8), bbox 하단 중앙을 map 좌표로 변환 | 호모그래피 보정이 틀어지면 좌표가 밀린다 |
| 로봇의 RC카 | OAK-D RGB에서 YOLO(conf 0.5). bbox 가로 위치로 방향각(수평 화각 69°)을 구하고, bbox 중심 5×5 픽셀 depth 중앙값으로 거리를 구한다 | 빠르게 돌면 영상이 흔들려 놓친다 |
| 라이다 | `/scan`이 없으면 AMCL이 `map→odom` TF를 못 만든다. 5초간 없으면 `start_motor`를 호출한다 | 이미 도는 라이다에 호출하면 드라이버가 멈출 수 있어 `/scan`이 없을 때만 호출한다 |

모델 학습과 비교 결과는 [AMR-VISION.md](models/AMR-VISION.md)에 있다. YOLOv8n/s, YOLO11n/s, YOLO26n/s를 같은 조건으로 비교했고 YOLO26n이 test mAP50-95 0.9773, 3.17 ms/img로 가장 좋았다.

## 2. 플로우 차트

### 2.1 상태 전환

```mermaid
stateDiagram-v2
  [*] --> APPROACH
  APPROACH --> CHASE: 웹캠 좌표 근처 도착 후<br/>로봇 카메라에 RC카가 보임
  CHASE --> SEARCH: 3초 이상 못 봄
  SEARCH --> CHASE: 회전 중 RC카 발견
  SEARCH --> APPROACH: 한 바퀴 돌아도 없음
```

### 2.2 동작 순서도

```mermaid
flowchart TD
  start(["시작"]) --> dock{"도킹 상태?"}
  dock -- 예 --> wait["웹캠에서 RC카 탐지될 때까지 대기"] --> undock["언도킹 + 초기 위치 설정"]
  dock -- 아니오 --> manual["RViz에서 initial pose 지정"]
  undock --> ready["라이다 · TF · Nav2 active 확인"]
  manual --> ready
  ready --> ap["APPROACH<br/>웹캠 좌표 → Nav2 goal<br/>경로상 1.0 m 남으면 정지"]
  ap --> seen{"도착했고 로봇 카메라에 보임?"}
  seen -- 아니오 --> ap
  seen -- 예 --> ch["CHASE<br/>bbox 방향 + depth 거리 → map 좌표<br/>→ Nav2 goal (1.0 m 유지)"]
  ch --> near{"1.0 m 안?"}
  near -- 예 --> rot["goal 취소, 제자리 회전으로<br/>RC카를 화면 중앙에 유지"]
  near -- 아니오 --> lost
  rot --> lost{"3초 이상 못 봄?"}
  lost -- 아니오 --> ch
  lost -- 예 --> se["SEARCH<br/>goal 취소, 360° 회전<br/>마지막으로 본 쪽부터"]
  se --> found{"RC카 발견?"}
  found -- 예 --> ch
  found -- 한 바퀴 없음 --> ap
```

| 상황 | 처리 |
| --- | --- |
| 웹캠 좌표가 4초 넘게 안 옴 | 새 목표를 보내지 않는다. 진행 중인 Nav2 목표는 유지 |
| 목표가 0.2 m 미만으로 움직임 | goal을 다시 보내지 않는다 |
| 회전 각도를 못 잼(TF 없음 등) | 탐색 25초 후 종료 |
| nav2가 TF 없이 먼저 떠서 bringup 중단 | 30초 지나도 준비 안 되면 노드를 직접 configure/activate |
| 종료 | 속도 0 발행 |

### 2.3 주요 상수

| 상수 | 값 | 의미 |
| --- | --- | --- |
| `STANDOFF` | 1.0 m | 접근 단계에서 RC카까지 남길 거리 |
| `CHASE_DIST` | 1.0 m | 추적 단계에서 유지할 거리 |
| `SEARCH_AFTER` | 3.0 s | 이 시간 못 보면 탐색 시작 |
| `SEARCH_ANG_VEL` | 0.6 rad/s | 탐색 회전 속도. 빠르면 YOLO가 놓친다(한 바퀴 약 10초) |
| `K_ANG`, `MAX_ANG` | 1.2, 1.0 rad/s | 제자리 회전 P 게인과 최대 각속도 |
| `CONF_THRESHOLD` | 0.5 | 로봇 카메라 탐지 기준 |

## 3. 운영체제 환경

| 항목 | 값 |
| --- | --- |
| ROS 배포판 | ROS 2 Jazzy |
| Python | 3.x (ROS 2 Jazzy 기본) |
| 빌드 | colcon |
| 학습 환경 | RTX 3060 Laptop GPU (6GB), Ultralytics 8.4.170 |

### 워크스페이스 배치

```text
amr-mini-project/
├── src/
│   └── rokey_pjt/       # 최종 ROS 2 패키지 (노드 전부)
├── config/              # nav2.yaml, nav2_avoid.yaml, custom_data.yaml
├── maps/                # SLAM 지도 (auto_slam_b3, teleop_map)
├── models/              # my_best26n.pt, yolov8nbest.pt, webcam_H.npy, yolo88.zip, AMR-VISION.md
├── scripts/
│   ├── yolo/            # 학습 결과 통계·비교, 이미지 추출
│   ├── calibration/     # check_calib.py
│   └── nav_recovery_fetch.sh
├── notebooks/           # YOLO 학습 노트북
├── results/             # 학습 결과(runs), 보정 로그
├── bags/                # 원본 rosbag (git 제외)
├── archive/             # 연습용 패키지 (day3, pub_sub, test_nv2, turtlebot4_beep)
└── docs/                # 설계 메모, 이미지
```

### Nav2 설정

| 파일 | 특징 |
| --- | --- |
| `config/nav2.yaml` | `initial_transform_timeout` 600초(도킹 중 nav2를 먼저 띄워도 중단되지 않음), inflation 반경 0.55 m(통로 가운데로 경로 생성) |
| `config/nav2_avoid.yaml` | inflation 반경 0.30 m |

## 4. 사용한 장비 목록

### 4.1 로봇 · 센서 · 카메라

| 장비 | 모델 | 비고 |
| --- | --- | --- |
| 로봇 | TurtleBot4 | 네임스페이스 `/robot6` |
| 로봇 카메라 | OAK-D | RGB + depth. 수평 화각 69° |
| 라이다 | TurtleBot4 2D 라이다 | AMCL, 장애물 회피 |
| 고정 웹캠 | USB 웹캠 | 640 × 480, 15 FPS 발행. `webcam_index` 기본값 2 |
| 추적 대상 | RC카 | YOLO 클래스 `car` (`dummy`는 무시) |
| PC | 웹캠 PC, 로봇 PC | 같은 `ROS_DOMAIN_ID` |

- 웹캠 인덱스는 0이 노트북 내장, 2가 USB 웹캠이다. 환경에 따라 `-p webcam_index:=<번호>`로 바꾼다.

### 4.2 지도

`maps/auto_slam_b3`(자동 탐색 SLAM), `maps/teleop_map`(수동 조종 SLAM). 해상도 0.05 m/px.

## 5. 의존성

### 5.1 ROS 2 (apt)

```bash
sudo apt install ros-jazzy-desktop ros-jazzy-navigation2 ros-jazzy-nav2-bringup \
  ros-jazzy-cv-bridge ros-jazzy-vision-msgs ros-jazzy-irobot-create-msgs
```

`turtlebot4_navigation`, `nav2_simple_commander`도 쓴다. `rokey_pjt/package.xml`의 `exec_depend`는 `rclpy`, `irobot_create_msgs`, `builtin_interfaces`, `vision_msgs`, `visualization_msgs`다.

### 5.2 Python (pip)

```text
ultralytics 8.4.170 · torch · opencv-python · numpy
```

## 6. 실행 순서

### 0. 빌드와 환경 (모든 PC, 처음 한 번)

```bash
colcon build --packages-select rokey_pjt     # 저장소 루트에서
source install/setup.bash
export ROS_DOMAIN_ID=<같은 값>
```

저장소 루트에서 빌드하면 `models/`를 자동으로 찾는다. 다른 폴더를 워크스페이스로 빌드했다면 `export AMR_ROOT=<저장소 경로>`를 지정한다.

### 1. 웹캠 보정 (처음 한 번, 웹캠을 옮겼을 때)

```bash
ros2 run rokey_pjt calibrate_webcam_v2    # 바닥 점 4개 이상 클릭 → a(amcl 위치) → s(저장)
python3 scripts/calibration/check_calib.py    # 저장된 H 검증, ROS 불필요
```

### 2. 로봇 PC

저장소 루트에서 실행한다. 터미널을 나눠서 순서대로 띄운다.

```bash
# 1) Localization
ros2 launch turtlebot4_navigation localization.launch.py namespace:=/robot6 \
  map:=$PWD/maps/auto_slam_b3.yaml

# 2) RViz2
ros2 launch turtlebot4_viz view_navigation.launch.py namespace:=/robot6

# 3) Navigation
ros2 launch turtlebot4_navigation nav2.launch.py namespace:=/robot6 \
  params_file:=$PWD/config/nav2.yaml

# 4) 로봇 노드
ros2 run rokey_pjt rc_car_follower --ros-args -r __ns:=/robot6 -r /tf:=tf -r /tf_static:=tf_static
```

- 4)의 `/tf`, `/tf_static` remap은 로봇 네임스페이스(`/robot6`)의 TF를 읽기 위한 것이다.
- nav2는 `rc_car_follower` 전/후 언제 실행해도 된다. 도킹 상태면 웹캠이 RC카를 볼 때까지 도크에서 기다린다. 도킹 상태가 아니면 RViz에서 initial pose를 직접 지정한다.
- `config/nav2_avoid.yaml`은 inflation 반경이 0.30 m로 작다(`nav2.yaml`은 0.55 m). 좁은 곳에서 경로가 안 나오면 `params_file`을 이 파일로 바꿔 쓴다.

### 3. 웹캠 PC

```bash
ros2 run rokey_pjt webcam_detector --ros-args -p webcam_index:=2 -p classes:="['car']"
```

### 정지

`Ctrl+C`로 노드를 끄면 속도 0을 발행한다.

### nav2 bringup 복구

```bash
bash scripts/nav_recovery_fetch.sh    # Nav2 lifecycle 노드를 순서대로 직접 활성화
```

### YOLO 학습 · 비교 (선택)

```bash
unzip models/yolo88.zip -d models/yolo88
python scripts/yolo/yolo_stats.py car_dummy_26n
python scripts/yolo/yolo_compare.py
```

노트북은 `notebooks/yolo_local.ipynb`다. 자세한 사용법은 [YOLO_WORKFLOW.md](docs/amr/YOLO_WORKFLOW.md), 학습 결과는 [YOLO_TRAINING_REPORT.md](docs/amr/YOLO_TRAINING_REPORT.md)에 있다.
