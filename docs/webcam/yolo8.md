## 요약

동일한 데이터셋(car/dummy 2클래스)으로 YOLOv8n, YOLOv8s, YOLOv8m을 각각 학습·검증·테스트하여 모델 크기에 따른 정확도·효율성 trade-off를 비교

## 상세정보

동일 데이터셋(train 158장, valid 30장, test 10장), 동일 학습 설정(epochs 100, patience 20, imgsz 640)으로 세 모델을 각각 학습 (단, Colab RAM 제약으로 배치 크기는 yolov8n=32, yolov8s=16, yolov8m=8로 차이가 있었음 — 하단 댓글 참고) 추론 속도는 세 모델 모두 동일한 T4 GPU에서 워밍업 후 평균으로 측정해 공정하게 비교함

| 구분 | 지표 | YOLOv8n | YOLOv8s | YOLOv8m |
| --- | --- | --- | --- | --- |
| **Training** | Hyperparameters | epochs=100, patience=20, batch=32, imgsz=640 | epochs=100, patience=20, batch=16, imgsz=640 | epochs=100, patience=20, batch=8, imgsz=640 |
|  | # Epochs (ending) | 100 | 76 (조기 종료) | 100 |
|  | Total Training Time | 약 4.0분 (추정) | 약 4.2분 (추정) | 20.1분 |
| **Validation** | mAP50 | 0.995 | 0.995 | 0.995 |
|  | mAP50-95 | 0.9923 | 0.9935 | 0.9932 |
|  | Precision / Recall | 0.998 / 1.000 | 0.997 / 1.000 | 0.998 / 1.000 |
|  | F1 Confidence | 1.00 at 0.906 | 1.00 at 0.842 | 1.00 at 0.876 |
| **Test Inference** | % Correct Predictions | 99.48% | 99.75% | 99.47% |
|  | Inference speed (T4 GPU) | 15.19 ms | 18.59 ms (×1.2) | 43.68 ms (×2.9) |
|  | Average Confidence | 0.986 | 0.966 | 0.964 |
| **Model** | 파라미터 수 | 3.01M | 11.14M (×3.7) | 25.86M (×8.6) |
|  | 가중치 파일 크기 | 5.97MB | 21.48MB (×3.6) | 49.63MB (×8.3) |

## 결과

YOLOv8s와 YOLOv8m은 YOLOv8n 대비 mAP50, Recall 등 핵심 정확도 지표에서 차이가 없었으며(mAP50-95 기준 최대 0.12%p, test 세트 정답률 기준 0.3%p 이내의 오차 범위 차이), test 세트 평균 confidence는 오히려 YOLOv8n이 0.986으로 가장 높게 측정됨. 반면 YOLOv8n 대비 파라미터 수는 YOLOv8s 3.7배·YOLOv8m 8.6배, 모델 용량은 3.6배·8.3배 증가했고 추론 속도는 YOLOv8s가 22%, YOLOv8m이 약 2.9배 느려짐. 모델을 키워도 정확도 이득이 없다는 것은 본 데이터셋(2클래스, 단순 형태의 객체)이 YOLOv8n만으로도 충분히 학습 가능한 난이도임을 의미하며, 실시간 처리가 중요한 로봇 제어 환경에서는 정확도 손실 없이 가장 가볍고 빠른 **YOLOv8n을 최종 선택**하는 것이 합리적임

## 추가 비교: YOLO11 포함 재측정

동일 데이터셋으로 YOLO11n·s·m까지 학습해 YOLOv8과 한 번에 비교함. 위 표와 수치가 다른 항목은 재측정 기준이며, 추론 속도는 valid+test 이미지를 3회 반복해 batch 1, FP32, 워밍업 후 중앙값으로 측정함. test 정답률은 conf ≥ 0.25, IoU ≥ 0.5 기준 TP/(TP+FP)이며 test 객체 20개를 모두 검출함(6개 모델 모두 TP 20, FP 0, FN 0).

### 핵심 지표 표

![모델 비교 - 핵심 지표 표](../images/comparison_tables.png)

| 모델 | Epochs (best) | 학습 시간 | mAP50 | mAP50-95 | 추론 속도 | FPS | 평균 confidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| yolo11n | 93 (63) | 4.3분 | 0.995 | 0.992 | 10.2 ms | 80 | 0.976 |
| yolo11s | 100 (75) | 5.5분 | 0.995 | **0.995** | 11.6 ms | 74 | 0.952 |
| yolo11m | 100 (100) | 12.9분 | 0.995 | 0.949 | 30.1 ms | 31 | 0.925 |
| **yolo8n** | 89 (69) | 3.6분 | 0.995 | 0.992 | **6.0 ms** | **128** | **0.986** |
| yolo8s | 56 (36) | **3.0분** | 0.995 | 0.994 | 13.9 ms | 63 | 0.966 |
| yolo8m | 100 (83) | 20.1분 | 0.995 | 0.993 | 39.6 ms | 24 | 0.964 |

### 학습 곡선과 속도·정확도 비교

![모델 비교 - 학습 곡선 및 속도·정확도](../images/comparison_graphs.png)

- **mAP50은 6개 모델 모두 0.995로 동일함.** 이 데이터셋에서는 모델 종류와 크기로 정확도가 갈리지 않음
- **yolo11m만 mAP50-95가 0.949로 낮음.** 학습 곡선에서 수렴이 가장 느렸고(초기 loss가 높고 mAP50-95가 100 epoch까지 계속 오름), 같은 100 epoch 안에서 덜 수렴한 것으로 보임
- **속도는 yolo8n이 6.0 ms(128 FPS)로 가장 빠름.** n 크기에서는 YOLOv8이 YOLO11보다 약 1.7배 빠르고, m에서는 반대로 YOLO11m이 더 빠름
- Speed vs accuracy 그래프에서 yolo8n은 가장 왼쪽(빠름)이면서 정확도가 최상단 군집에 속해 **YOLOv8n 선택을 뒷받침함**
- 하이퍼파라미터 표 기준으로 YOLO11은 patience 30·batch 16, YOLOv8은 patience 20·batch 32/16/8로 설정이 달라 완전한 동일 조건 비교는 아님

## 영향

본 프로젝트는 로봇 제어와 연동되는 실시간 객체 탐지가 필요하며, 모델 추론 속도가 전체 파이프라인 지연시간에 직접 영향을 줌. 정확도 손실 없이 더 가볍고 빠른 모델을 선택할 수 있다면 실시간성 확보에 유리하므로, n·s·m 세 단계 비교 결과는 모델 선택 의사결정에 직접적인 근거가 됨

## 처리한 단계

- 동일 데이터셋으로 YOLOv8n, YOLOv8s, YOLOv8m 각각 학습 (최대 100 epochs, patience 20)
- `model.val()`로 Precision/Recall/mAP50/mAP50-95/F1 수집, F1-Confidence 곡선에서 F1 최적 confidence 확인
- test 세트(10장)로 정답률(% Correct Predictions)과 평균 confidence 측정
- 동일 T4 GPU에서 추론 속도(ms/장) 측정, 파라미터 수·가중치 파일 크기 비교
- YOLOv8n·YOLOv8s는 학습 기록(results.csv)이 백업되지 않아 `best.pt` 내부 학습 기록으로 종료 epoch·학습 시간 추정
- 비교표 작성 및 결과 드라이브 백업 (YOLOv8m은 학습 결과 폴더 전체 백업)

## 다음 단계

- 실 배포 시 적용할 confidence threshold(YOLOv8n의 F1 최적점인 약 0.9 부근)를 기준으로 confusion matrix 재확인해 운영 기준값 확정
- test 세트가 10장으로 작아 데이터 추가 확보 시 재검증
- 필요 시 YOLO11n 등 신세대 아키텍처와의 추가 비교 검토
- 최종 선정된 YOLOv8n 모델로 실제 로봇 환경에서 실시간 추론 테스트 진행

## 댓글

학습 시 배치 크기가 YOLOv8n=32, YOLOv8s=16, YOLOv8m=8로 달랐음(Colab RAM 제약 때문). 정확도와 추론 속도는 동일 조건에서 측정되어 결론에는 영향 없음. 다만 배치가 작을수록 epoch당 학습 시간이 늘어나므로 Total Training Time은 참고용으로만 비교할 것

YOLOv8n·YOLOv8s의 학습 시간은 `best.pt`에 남은 기록을 종료 epoch 기준으로 환산한 추정값이며, YOLOv8m은 results.csv 실측값임

**하이퍼파라미터에 대한 연구가 더 있었으면 좋았을거 같다**