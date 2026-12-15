#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
here="$PWD"
tools="$(cd ../../../.. && pwd)/baoan_env"
py=python3
if [[ -x "$tools/py/bin/python" ]]; then py="$tools/py/bin/python"; fi
py="${BAOAN_PYTHON:-$py}"
sumo_bin="${SUMO_BIN_DIR:-$HOME/Documents/Codex/2026-12-13/clever-sumo-sionna-ns3-simulation/.venv-tools/bin}"
if [[ -d "$sumo_bin" ]]; then export PATH="$sumo_bin:$PATH"; fi
export PYTHONPATH="$here/scripts:$here/../scripts${PYTHONPATH:+:$PYTHONPATH}"
export OPENBLAS_NUM_THREADS=1
if [[ -z "${DRJIT_LIBLLVM_PATH:-}" && -e /usr/lib/x86_64-linux-gnu/libLLVM-21.so ]]; then
    export DRJIT_LIBLLVM_PATH=/usr/lib/x86_64-linux-gnu/libLLVM-21.so
fi
mkdir -p local results
mobility() {
    "$py" scripts/mobility.py
    "$py" scripts/validate.py
}
radar() {
    "$py" -c 'from validate import gate; gate()'
    matlab -nojvm -nodisplay -batch "addpath('scripts'); baoan_ekf"
}
audit() {
    "$py" scripts/audit.py
    "$py" scripts/view.py
    "$py" scripts/check.py
}
joint() {
    "$py" scripts/joint.py
    audit
}
case "${1:-check}" in
    check) "$py" scripts/check.py ;;
    mobility) mobility ;;
    rt) "$py" scripts/channels.py ;;
    radar) radar ;;
    joint) joint ;;
    audit) audit ;;
    all) mobility; "$py" scripts/channels.py; radar; joint ;;
    mpc-check|mpc-pilot|mpc-report|mpc-routes)
        dir=turn_control/opportunity
        export PYTHONPATH="$here/$dir:$here/turn_control/yield_control:$here/turn_control/horizon:$here/turn_control/capacity:$here/turn_control/ceilings:$here/turn_control/rolling:$here/turn_control/loss:$here/turn_control/confidence:$here/turn_control/rate_queue:$here/turn_control/age_slack:$here/turn_control/due:$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        phases=(target focus)
        flags=()
        if [[ "$1" == mpc-pilot ]]; then
            "$py" -c 'from turn_build import build; build(decision=True)'
        elif [[ "$1" == mpc-routes ]]; then
            "$py" -c 'from verify_mpc import gate; gate()'
            phases=(routes)
        fi
        if [[ "$1" != mpc-check ]]; then flags+=(--write); fi
        "$py" "$dir/test_mpc.py"
        for phase in "${phases[@]}"; do
            if [[ "$1" == mpc-pilot || "$1" == mpc-routes ]]; then
                "$py" "$dir/study_mpc.py" "$phase"
                "$py" "$dir/verify_mpc.py" "$phase" --audit --write
                "$py" "$dir/replay_mpc.py" "$phase" --traces --write
            else
                "$py" "$dir/verify_mpc.py" "$phase" "${flags[@]}"
                "$py" "$dir/replay_mpc.py" "$phase" "${flags[@]}"
            fi
        done
        "$py" -c 'from verify_mpc import subsets; subsets()'
        if [[ "$1" == mpc-pilot || "$1" == mpc-report ]]; then
            "$py" "$dir/room_mpc.py" --solve --write
        else
            "$py" "$dir/room_mpc.py"
        fi
        if [[ "$1" != mpc-check ]]; then "$py" "$dir/plot_mpc.py"; fi
        ;;
    yield-check|yield-pilot|yield-report|yield-routes)
        dir=turn_control/yield_control
        export PYTHONPATH="$here/$dir:$here/turn_control/horizon:$here/turn_control/capacity:$here/turn_control/ceilings:$here/turn_control/rolling:$here/turn_control/loss:$here/turn_control/confidence:$here/turn_control/rate_queue:$here/turn_control/age_slack:$here/turn_control/due:$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        phases=(draft target2 focus2 target focus)
        flags=()
        if [[ "$1" == yield-pilot ]]; then
            "$py" -c 'from turn_build import build; [build(horizon=v) for v in (3,4,5)]'
        elif [[ "$1" == yield-routes ]]; then
            "$py" -c 'from verify_yield import gate; gate()'
            phases=(routes)
        fi
        if [[ "$1" != yield-check ]]; then flags+=(--write); fi
        "$py" "$dir/test_yield.py"
        for phase in "${phases[@]}"; do
            if [[ "$1" == yield-pilot || "$1" == yield-routes ]]; then
                "$py" "$dir/study_yield.py" "$phase"
                "$py" "$dir/verify_yield.py" "$phase" --audit --write
                "$py" "$dir/replay_yield.py" "$phase" --traces --write
            else
                "$py" "$dir/verify_yield.py" "$phase" "${flags[@]}"
                "$py" "$dir/replay_yield.py" "$phase" "${flags[@]}"
            fi
            "$py" "$dir/diagnose_yield.py" "$phase" "${flags[@]}"
        done
        "$py" -c 'from verify_yield import subsets; subsets()'
        if [[ "$1" != yield-check ]]; then "$py" "$dir/plot_yield.py"; fi
        ;;
    horizon-check|horizon-pilot|horizon-report|horizon-routes)
        dir=turn_control/horizon
        export PYTHONPATH="$here/turn_control/horizon:$here/turn_control/capacity:$here/turn_control/ceilings:$here/turn_control/rolling:$here/turn_control/loss:$here/turn_control/confidence:$here/turn_control/rate_queue:$here/turn_control/age_slack:$here/turn_control/due:$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        phases=(target focus target2 focus2 cross)
        run_horizon_phase() {
            "$py" "$dir/study_horizon.py" "$1"
            "$py" "$dir/audit_horizon.py" "$1"
            "$py" "$dir/verify_horizon.py" --write "$1"
            "$py" "$dir/replay_horizon.py" --traces --write "$1"
        }
        if [[ "$1" == horizon-pilot ]]; then
            "$py" -c 'from turn_build import build; build(horizon=1); build(horizon=2)'
            for phase in "${phases[@]}"; do run_horizon_phase "$phase"; done
        elif [[ "$1" == horizon-routes ]]; then
            "$py" -c 'from verify_horizon import gate; gate()'
            run_horizon_phase routes
            exit 0
        fi
        flags=()
        if [[ "$1" != horizon-check ]]; then flags+=(--write); fi
        "$py" "$dir/verify_horizon.py" "${flags[@]}" "${phases[@]}"
        "$py" "$dir/replay_horizon.py" "${flags[@]}" "${phases[@]}"
        "$py" "$dir/radio_compare.py" "${flags[@]}"
        "$py" "$dir/test_horizon.py"
        if [[ "$1" != horizon-check ]]; then "$py" "$dir/plot_horizon.py"; fi
        ;;
    capacity-check|capacity-train|capacity-focus|capacity-routes|capacity-study|capacity-report|capacity-solve)
        dir=turn_control/capacity
        export PYTHONPATH="$here/turn_control/capacity:$here/turn_control/ceilings:$here/turn_control/rolling:$here/turn_control/loss:$here/turn_control/confidence:$here/turn_control/rate_queue:$here/turn_control/age_slack:$here/turn_control/due:$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == capacity-train ]]; then
            "$py" "$dir/capacity_model.py"
            exit 0
        fi
        if [[ "$1" == capacity-check ]]; then
            "$py" "$dir/test_capacity.py"
            "$py" "$dir/verify_capacity.py"
            "$py" "$dir/replay_capacity.py" stress focus routes
            "$py" "$dir/headroom.py" stress focus routes
            exit 0
        fi
        if [[ "$1" == capacity-solve ]]; then
            "$py" "$dir/headroom.py" --solve --write stress focus routes
            exit 0
        fi
        run_capacity_phase() {
            "$py" "$dir/study_capacity.py" "$1"
            "$py" "$dir/audit_capacity.py" "$1"
            "$py" "$dir/replay_capacity.py" --traces --write "$1"
            "$py" "$dir/headroom.py" --solve --write "$1"
        }
        if [[ "$1" == capacity-focus || "$1" == capacity-study ]]; then
            "$py" -c 'from turn_build import build; build(capacity=True)'
            run_capacity_phase stress
            run_capacity_phase focus
            "$py" "$dir/verify_capacity.py" --gate --write
            if [[ "$1" == capacity-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != capacity-report ]]; then run_capacity_phase routes; fi
        "$py" "$dir/verify_capacity.py" --write
        "$py" "$dir/replay_capacity.py" --write stress focus routes
        "$py" "$dir/headroom.py" --write stress focus routes
        "$py" -c 'from plot_loss import plot; from verify_capacity import OUT, read; plot(dest=OUT,read=read,baseline="loss")'
        ;;
    ceilings-check|ceilings-study|ceilings-solve|ceilings-report)
        dir=turn_control/ceilings
        export PYTHONPATH="$here/turn_control/rolling:$here/turn_control/loss:$here/turn_control/confidence:$here/turn_control/rate_queue:$here/turn_control/age_slack:$here/turn_control/due:$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == ceilings-check ]]; then
            "$py" "$dir/check_bounds.py"
            exit 0
        fi
        if [[ "$1" == ceilings-solve ]]; then
            "$py" "$dir/test_bounds.py"
            "$py" "$dir/queue_bound.py"
            "$py" "$dir/check_bounds.py"
            exit 0
        fi
        if [[ "$1" == ceilings-study ]]; then
            "$py" "$dir/test_bounds.py"
            "$py" -c 'from turn_build import build; build(ceilings=True)'
            "$py" "$dir/run_oracle.py"
            "$py" "$dir/resource.py"
            "$py" "$dir/sites.py"
            "$py" "$dir/decisions.py"
            "$py" "$dir/queue_bound.py" --traces --write
            "$py" "$dir/timing.py"
        fi
        "$py" "$dir/check_bounds.py" --write
        "$py" "$dir/plot_bounds.py"
        ;;
    rolling-check|rolling-focus|rolling-routes|rolling-study|rolling-report|rolling-weak)
        dir=turn_control/rolling
        export PYTHONPATH="$here/turn_control/rolling:$here/turn_control/loss:$here/turn_control/confidence:$here/turn_control/rate_queue:$here/turn_control/age_slack:$here/turn_control/due:$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == rolling-check ]]; then
            "$py" "$dir/test_rolling.py"
            "$py" "$dir/verify_rolling.py"
            "$py" "$dir/replay_rolling.py" focus routes
            "$py" "$dir/examples.py"
            "$py" "$dir/weak.py"
            exit 0
        fi
        if [[ "$1" == rolling-weak ]]; then
            "$py" "$dir/weak.py" --run
            exit 0
        fi
        run_rolling_phase() {
            "$py" "$dir/study_rolling.py" "$1"
            "$py" "$dir/audit_rolling.py" "$1"
            "$py" "$dir/replay_rolling.py" --traces --write "$1"
            if [[ "$1" == routes ]]; then "$py" "$dir/examples.py" --traces; fi
        }
        if [[ "$1" == rolling-focus || "$1" == rolling-study ]]; then
            "$py" -c 'from turn_build import build; build(rolling=True)'
            run_rolling_phase focus
            "$py" "$dir/verify_rolling.py" --gate --write
            if [[ "$1" == rolling-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != rolling-report ]]; then run_rolling_phase routes; fi
        "$py" "$dir/verify_rolling.py" --write
        "$py" "$dir/replay_rolling.py" --write focus routes
        "$py" -c 'from plot_loss import plot; from verify_rolling import OUT, read; plot(dest=OUT,read=read,baseline="loss")'
        ;;
    loss-check|loss-focus|loss-routes|loss-study|loss-report|loss-radio)
        dir=turn_control/loss
        export PYTHONPATH="$here/turn_control/confidence:$here/turn_control/rate_queue:$here/turn_control/age_slack:$here/turn_control/due:$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == loss-check ]]; then
            "$py" "$dir/test_loss.py"
            "$py" "$dir/verify_loss.py"
            "$py" "$dir/evidence_loss.py" focus routes
            "$py" "$dir/window_loss.py" focus routes
            if [[ -f "$dir/results/radio.csv" ]]; then
                "$py" "$dir/radio_study.py"
                "$py" "$dir/repair_trace.py"
            fi
            exit 0
        fi
        if [[ "$1" == loss-radio ]]; then
            "$py" -c 'from turn_build import build; build(loss_radio=True)'
            "$py" "$dir/radio_study.py" --run
            "$py" "$dir/repair_trace.py" --run
            exit 0
        fi
        run_loss_phase() {
            "$py" "$dir/study_loss.py" "$1"
            "$py" "$dir/audit_loss.py" "$1"
            "$py" "$dir/replay_loss.py" "$1"
            "$py" "$dir/window_loss.py" --traces --write "$1"
            "$py" "$dir/evidence_loss.py" --write "$1"
        }
        if [[ "$1" == loss-focus || "$1" == loss-study ]]; then
            "$py" -c 'from turn_build import build; build(loss=True)'
            run_loss_phase focus
            "$py" "$dir/verify_loss.py" --gate --write
            if [[ "$1" == loss-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != loss-report ]]; then run_loss_phase routes; fi
        "$py" "$dir/verify_loss.py" --write
        "$py" "$dir/evidence_loss.py" --write focus routes
        "$py" "$dir/window_loss.py" --write focus routes
        "$py" "$dir/plot_loss.py"
        ;;
    confidence-check|confidence-focus|confidence-routes|confidence-study|confidence-report|confidence-regression)
        dir=turn_control/confidence
        export PYTHONPATH="$here/turn_control/rate_queue:$here/turn_control/age_slack:$here/turn_control/due:$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == confidence-regression ]]; then
            "$py" "$dir/regression.py" --run
            exit 0
        fi
        if [[ "$1" == confidence-check ]]; then
            "$py" "$dir/test_conf.py"
            "$py" "$dir/verify_conf.py"
            "$py" "$dir/evidence.py" focus routes
            if [[ -f "$dir/results/regression.csv" ]]; then
                "$py" "$dir/regression.py"
            fi
            exit 0
        fi
        if [[ "$1" == confidence-focus || "$1" == confidence-study ]]; then
            "$py" -c 'from turn_build import build; build(confidence=True)'
            "$py" "$dir/study_conf.py" focus
            "$py" "$dir/audit_conf.py" focus
            "$py" "$dir/diagnostic.py" focus
            "$py" "$dir/verify_conf.py" --gate --write
            if [[ "$1" == confidence-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != confidence-report ]]; then
            "$py" "$dir/study_conf.py" routes
            "$py" "$dir/audit_conf.py" routes
            "$py" "$dir/diagnostic.py" routes
        fi
        "$py" "$dir/verify_conf.py" --write
        "$py" "$dir/evidence.py" --write focus routes
        "$py" "$dir/plot_conf.py"
        ;;
    rate-check|rate-focus|rate-routes|rate-study|rate-report)
        dir=turn_control/rate_queue
        export PYTHONPATH="$here/turn_control/age_slack:$here/turn_control/due:$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == rate-check ]]; then
            "$py" "$dir/test_rate.py"
            "$py" "$dir/verify_rate.py"
            "$py" "$dir/evidence.py" focus routes
            if [[ -f "$dir/results/regression.csv" ]]; then
                "$py" "$dir/regression.py"
            fi
            exit 0
        fi
        if [[ "$1" == rate-focus || "$1" == rate-study ]]; then
            "$py" -c 'from turn_build import build; build(rate_queue=True)'
            "$py" "$dir/study_rate.py" focus
            "$py" "$dir/audit_rate.py" focus
            "$py" "$dir/replay_rate.py" focus
            "$py" "$dir/forecast_audit.py" focus
            "$py" "$dir/verify_rate.py" --gate
            if [[ "$1" == rate-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != rate-report ]]; then
            "$py" "$dir/study_rate.py" routes
            "$py" "$dir/audit_rate.py" routes
            "$py" "$dir/replay_rate.py" routes
            "$py" "$dir/forecast_audit.py" routes
        fi
        "$py" "$dir/verify_rate.py" --write
        "$py" "$dir/evidence.py" --write focus routes
        "$py" "$dir/plot_rate.py"
        ;;
    age-check|age-prior|age-focus|age-routes|age-study|age-report)
        dir=turn_control/age_slack
        export PYTHONPATH="$here/turn_control/due:$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == age-check ]]; then
            "$py" "$dir/test_age.py"
            "$py" "$dir/verify_age.py"
            "$py" "$dir/evidence.py"
            "$py" "$dir/replay_age.py" focus routes
            "$py" "$dir/cohorts.py"
            exit 0
        fi
        if [[ "$1" == age-prior ]]; then
            "$py" "$dir/audit_age.py" prior
            exit 0
        fi
        if [[ "$1" == age-focus || "$1" == age-study ]]; then
            "$py" -c 'from turn_build import build; build(age_slack=True)'
            "$py" "$dir/study_age.py" focus
            "$py" "$dir/audit_age.py" focus
            "$py" "$dir/replay_age.py" --run focus
            "$py" "$dir/verify_age.py" --gate
            if [[ "$1" == age-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != age-report ]]; then
            "$py" "$dir/study_age.py" routes
            "$py" "$dir/audit_age.py" routes
            "$py" "$dir/replay_age.py" --run routes
        fi
        "$py" "$dir/verify_age.py" --write
        "$py" "$dir/evidence.py" --write
        "$py" "$dir/replay_age.py" --write focus routes
        if [[ "$1" != age-report ]]; then "$py" "$dir/cohorts.py" --run; fi
        "$py" "$dir/plot_age.py"
        ;;
    due-check|due-focus|due-routes|due-study|due-report|due-prior)
        dir=turn_control/due
        export PYTHONPATH="$here/turn_control/coverage_guard:$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == due-check ]]; then
            "$py" "$dir/test_due.py"
            "$py" "$dir/verify_due.py"
            "$py" "$dir/verify_evidence.py"
            exit 0
        fi
        if [[ "$1" == due-prior ]]; then
            "$py" "$dir/prior_bound.py"
            "$py" "$dir/audit_due.py" prior
            "$py" "$dir/replay_due.py" prior
            exit 0
        fi
        if [[ "$1" == due-focus || "$1" == due-study ]]; then
            "$py" -c 'from turn_build import build; build(due=True)'
            "$py" "$dir/study_due.py" focus
            "$py" "$dir/audit_due.py" focus
            "$py" "$dir/replay_due.py" focus
            "$py" "$dir/verify_due.py" --gate
            if [[ "$1" == due-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != due-report ]]; then
            "$py" "$dir/study_due.py" routes
            "$py" "$dir/audit_due.py" routes
            "$py" "$dir/replay_due.py" routes
        fi
        "$py" "$dir/verify_due.py" --write
        "$py" "$dir/verify_evidence.py" --write
        "$py" "$dir/plot_due.py"
        ;;
    coverage-check|coverage-focus|coverage-routes|coverage-study|coverage-report)
        dir=turn_control/coverage_guard
        export PYTHONPATH="$here/turn_control/urgent:$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == coverage-check ]]; then
            "$py" "$dir/test_coverage.py"
            "$py" "$dir/replay_diagnostic.py"
            "$py" "$dir/verify_coverage.py"
            exit 0
        fi
        if [[ "$1" == coverage-focus || "$1" == coverage-study ]]; then
            "$py" -c 'from turn_build import build; build(coverage=True)'
            "$py" "$dir/experiment_coverage.py" pilot
            "$py" "$dir/experiment_coverage.py" diagnostic
            "$py" "$dir/replay_diagnostic.py" --write
            "$py" "$dir/experiment_coverage.py" validation
            "$py" "$dir/check_traces.py" pilot validation
            "$py" "$dir/verify_coverage.py" --focus --write
            "$py" "$dir/verify_coverage.py" --gate
            if [[ "$1" == coverage-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != coverage-report ]]; then
            "$py" "$dir/experiment_coverage.py" routes
            "$py" "$dir/check_traces.py" routes
        fi
        "$py" "$dir/verify_coverage.py" --write
        "$py" "$dir/plot_coverage.py" validation routes
        ;;
    urgent-check|urgent-focus|urgent-routes|urgent-study|urgent-report)
        dir=turn_control/urgent
        export PYTHONPATH="$here/turn_control/recovery:$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == urgent-check ]]; then
            "$py" "$dir/test_urgent.py"
            "$py" "$dir/verify_urgent.py"
            exit 0
        fi
        if [[ "$1" == urgent-focus || "$1" == urgent-study ]]; then
            "$py" -c 'from turn_build import build; build(urgent=True)'
            "$py" "$dir/study.py" pilot
            "$py" "$dir/study.py" validation
            "$py" "$dir/verify_urgent.py" --gate
            if [[ "$1" == urgent-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != urgent-report ]]; then
            "$py" "$dir/study.py" routes
            "$py" "$dir/trace_audit.py"
        fi
        "$py" "$dir/verify_urgent.py" --write
        "$py" "$dir/plot_urgent.py"
        ;;
    recovery-check|recovery-focus|recovery-routes|recovery-report|recovery-study)
        dir=turn_control/recovery
        export PYTHONPATH="$here/turn_control/queue_limits:$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == recovery-check ]]; then
            "$py" "$dir/test_recovery.py"
            "$py" "$dir/verify_recovery.py"
            exit 0
        fi
        if [[ "$1" == recovery-focus || "$1" == recovery-study ]]; then
            "$py" -c 'from turn_build import build; build(recovery=True)'
            "$py" "$dir/study_recovery.py" pilot
            "$py" "$dir/study_recovery.py" validation
            "$py" "$dir/verify_recovery.py" --gate
            if [[ "$1" == recovery-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != recovery-report ]]; then
            "$py" "$dir/study_recovery.py" ablation
            "$py" "$dir/study_recovery.py" routes
            "$py" "$dir/diagnose.py"
        fi
        "$py" "$dir/verify_recovery.py" --write
        "$py" "$dir/plot_recovery.py"
        ;;
    limits-check|limits-focus|limits-routes|limits-report|limits-study)
        dir=turn_control/queue_limits
        export PYTHONPATH="$here/turn_control/timely:$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == limits-check ]]; then
            "$py" "$dir/test_limits.py"
            "$py" "$dir/verify_limits.py"
            exit 0
        fi
        if [[ "$1" == limits-focus || "$1" == limits-study ]]; then
            "$py" -c 'from turn_build import build; build(queue_limits=True)'
            "$py" "$dir/study_limits.py" pilot
            "$py" -c 'from queue_limits.verify_limits import gate; print(gate())'
            if [[ "$1" == limits-focus ]]; then exit 0; fi
        fi
        if [[ "$1" != limits-report ]]; then
            "$py" "$dir/study_limits.py" routes
            "$py" "$dir/ceiling.py"
        fi
        "$py" "$dir/verify_limits.py" --write
        "$py" "$dir/plot_limits.py"
        ;;
    timely-check|timely-inputs|timely-focus|timely-routes|timely-replay|timely-report|timely-study)
        dir=turn_control/timely
        export PYTHONPATH="$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        if [[ "$1" == timely-check ]]; then
            "$py" "$dir/test_timely.py"
            "$py" "$dir/verify_timely.py"
            exit 0
        fi
        if [[ "$1" == timely-inputs || "$1" == timely-study ]]; then
            "$py" "$dir/radio_heads.py"
            if [[ "$1" == timely-inputs ]]; then exit 0; fi
        fi
        if [[ "$1" == timely-focus || "$1" == timely-study ]]; then
            "$py" -c 'from turn_build import build; build(timely=True)'
            "$py" "$dir/run_study.py" pilot
            "$py" "$dir/run_study.py" coverage
            if [[ "$1" == timely-focus ]]; then exit 0; fi
        fi
        if [[ "$1" == timely-routes || "$1" == timely-study ]]; then
            "$py" "$dir/run_study.py" routes
        fi
        if [[ "$1" != timely-report ]]; then
            "$py" "$dir/gap_trace.py"
            "$py" "$dir/replay_queue.py"
        fi
        "$py" "$dir/verify_timely.py" --write
        "$py" "$dir/plot_timely.py"
        ;;
    refill-check|refill-diagnose|refill-focus|refill-routes|refill-study|refill-report)
        export PYTHONPATH="$here/turn_control/net_gain:$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        dir=turn_control/refill
        case "$1" in
            refill-check)
                "$py" "$dir/test_refill.py"
                "$py" "$dir/check_refill.py" ;;
            refill-diagnose) "$py" "$dir/gaps.py" ;;
            refill-focus|refill-study|refill-routes|refill-report)
                if [[ "$1" == refill-study || "$1" == refill-focus ]]; then
                    "$py" -c 'from turn_build import build; build(refill=True)'
                    "$py" "$dir/study.py" pilot
                    "$py" "$dir/study.py" validate
                    "$py" "$dir/study.py" ablate
                fi
                if [[ "$1" == refill-study || "$1" == refill-routes ]]; then
                    "$py" "$dir/study.py" routes
                    "$py" "$dir/study.py" sensitivity
                    "$py" "$dir/gaps.py" --current
                fi
                if [[ "$1" != refill-focus ]]; then
                    "$py" "$dir/check_refill.py" --write
                    "$py" "$dir/plot_refill.py"
                fi ;;
        esac ;;
    net-diagnose|net-check|net-focus|net-trace|net-routes|net-study|net-report)
        export PYTHONPATH="$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        dir=turn_control/net_gain
        if [[ "$1" == net-diagnose ]]; then
            "$py" "$dir/diagnose.py"
            exit 0
        fi
        if [[ "$1" == net-check ]]; then
            "$py" "$dir/test_verify.py"
            "$py" "$dir/verify_net.py"
            exit 0
        fi
        if [[ "$1" == net-study || "$1" == net-focus ]]; then
            "$py" -c 'from turn_build import build; build(net_gain=True)'
            "$py" "$dir/run_net.py" pilot
            "$py" "$dir/run_net.py" validate
        fi
        if [[ "$1" == net-study || "$1" == net-trace ]]; then
            "$py" "$dir/dynamic.py"
        fi
        if [[ "$1" == net-study || "$1" == net-routes ]]; then
            "$py" "$dir/run_net.py" routes
            "$py" "$dir/effects.py"
        fi
        if [[ "$1" == net-study || "$1" == net-routes || "$1" == net-report ]]; then
            "$py" "$dir/verify_net.py" --write
            "$py" "$dir/figure.py"
        fi ;;
    proactive-check|proactive-inputs|proactive-focus|proactive-study|proactive-report)
        export PYTHONPATH="$here/turn_control:$here/turn_control/service:$here/turn_control/continuous/blockage:$PYTHONPATH"
        dir=turn_control/proactive
        case "$1" in
            proactive-check) "$py" "$dir/report_match.py" ;;
            proactive-inputs)
                "$py" "$dir/diagnose.py"
                "$py" "$dir/scenes.py" ;;
            proactive-focus|proactive-study)
                "$py" -c 'from turn_build import build; build(proactive=True)'
                if [[ "$1" == proactive-study ]]; then
                    "$py" "$dir/experiment_match.py" truck pass45 pass70 full
                    "$py" "$dir/ablate.py" truck pass45 pass70
                    "$py" "$dir/audit_actions.py"
                    "$py" "$dir/report_match.py" --write
                    "$py" "$dir/plot_match.py"
                else
                    "$py" "$dir/experiment_match.py" truck pass45 pass70
                fi ;;
            proactive-report)
                "$py" "$dir/report_match.py" --write
                "$py" "$dir/plot_match.py" ;;
        esac ;;
    service-check|service-study|service-focus|service-follow|service-report)
        export PYTHONPATH="$here/turn_control:$here/turn_control/continuous/blockage:$PYTHONPATH"
        case "$1" in
            service-check) "$py" turn_control/service/report.py ;;
            service-report)
                "$py" turn_control/service/report.py --write
                "$py" turn_control/service/plot.py ;;
            service-follow)
                "$py" turn_control/service/moving.py
                matlab -nojvm -nodisplay -batch "addpath('scripts'); baoan_ekf(true)"
                "$py" -c 'from turn_build import build; build(forecast=True)'
                "$py" turn_control/service/follow.py ;;
            *)
                "$py" turn_control/service/layout.py
                "$py" -c 'from turn_build import build; build(service=True)'
                if [[ "$1" == service-study ]]; then
                    "$py" turn_control/service/trial.py study
                else
                    "$py" turn_control/service/trial.py
                fi ;;
        esac ;;
    stream-check|stream-focus|stream-study)
        export PYTHONPATH="$here/turn_control:$PYTHONPATH"
        if [[ "$1" == stream-check ]]; then
            "$py" turn_control/continuous/stream_report.py
        else
            "$py" -c 'from turn_build import build; build(continuous=True)'
            if [[ "$1" == stream-study ]]; then
                "$py" turn_control/continuous/run_stream.py full
                "$py" turn_control/continuous/stream_report.py --write
                "$py" turn_control/continuous/plot_stream.py
            else
                "$py" turn_control/continuous/run_stream.py
            fi
        fi ;;
    stream-service) "$py" turn_control/continuous/stream_report.py --require-tail ;;
    stream-bound-check) "$py" turn_control/continuous/stream_report.py --bound ;;
    stream-bound)
        export PYTHONPATH="$here/turn_control:$PYTHONPATH"
        "$py" -c 'from turn_build import build; build(continuous=True); build(bounded=True)'
        "$py" turn_control/continuous/bound_trial.py ;;
    blockage|blockage-check)
        if [[ "$1" == blockage ]]; then
            "$py" turn_control/continuous/blockage/traffic.py
            "$py" turn_control/continuous/blockage/paired_rt.py
        fi
        "$py" turn_control/continuous/blockage/analyze.py ;;
    exit-check|exit-focus|exit-study)
        export PYTHONPATH="$here/turn_control:$PYTHONPATH"
        if [[ "$1" == exit-check ]]; then
            "$py" turn_control/exit_control/verify.py
        else
            "$py" turn_control/turn_build.py
            "$py" -c 'from turn_build import build; build(trust=True); build(selective=True); build(exit_control=True)'
            if [[ "$1" == exit-study ]]; then
                "$py" turn_control/exit_control/trial.py full
                "$py" turn_control/exit_control/audit_exit.py
                "$py" turn_control/exit_control/verify.py --write
                "$py" turn_control/exit_control/plot_exit.py
            else
                "$py" turn_control/exit_control/trial.py
            fi
        fi ;;
    stable-check) "$py" turn_control/stability/verify.py ;;
    stable|stable-focus)
        export PYTHONPATH="$here/turn_control:$PYTHONPATH"
        "$py" turn_control/turn_build.py
        "$py" -c 'from turn_build import build; build(trust=True); build(stability=True)'
        "$py" turn_control/stability/trial.py pilot
        "$py" turn_control/stability/trial.py confirm
        if [[ "$1" == stable ]]; then
            "$py" turn_control/stability/trial.py full
            "$py" turn_control/stability/ablate.py
            "$py" -c 'from turn_build import build; build(selective=True)'
            "$py" turn_control/stability/selective.py repeat
            "$py" turn_control/stability/selective.py check
            "$py" turn_control/stability/review.py
            "$py" turn_control/stability/verify.py --write
            "$py" turn_control/stability/plot_cost.py
        fi ;;
    link|link-focus)
        export PYTHONPATH="$here/turn_control:$PYTHONPATH"
        "$py" -c 'from turn_build import build; build(trust=True)'
        "$py" turn_control/trust/study.py
        if [[ "$1" == link ]]; then
            "$py" turn_control/trust/validate_link.py all
            "$py" turn_control/trust/ablation.py
            "$py" turn_control/trust/inspect_links.py
            "$py" turn_control/trust/verify_link.py --write
            "$py" turn_control/trust/plot_link.py
        else
            "$py" turn_control/trust/validate_link.py
        fi ;;
    link-check) "$py" turn_control/trust/verify_link.py ;;
    turn|turn-focus)
        "$py" turn_control/turn_build.py
        if [[ "$1" == turn ]]; then
            "$py" turn_control/guard.py all
            "$py" turn_control/ablate.py
            "$py" turn_control/diagnose.py
            "$py" turn_control/analyze.py --write
            "$py" turn_control/plot.py
        else
            "$py" turn_control/guard.py
        fi ;;
    turn-check) "$py" turn_control/analyze.py ;;
    gui) [[ "${2:-6}" =~ ^[1-6]$ ]] || exit 2
         exec sumo-gui -c "network/R${2:-6}.sumocfg" --start ;;
    *) echo "Usage: ./run.sh {check|mobility|rt|radar|joint|audit|all|mpc-check|mpc-pilot|mpc-report|mpc-routes|yield-check|yield-report|yield-pilot|yield-routes|horizon-check|horizon-pilot|horizon-report|horizon-routes|capacity-check|capacity-train|capacity-focus|capacity-routes|capacity-study|capacity-report|capacity-solve|turn|turn-focus|turn-check|link|link-focus|link-check|stable|stable-focus|stable-check|exit-check|exit-focus|exit-study|stream-check|stream-focus|stream-study|service-check|service-study|service-focus|service-follow|service-report|proactive-inputs|proactive-focus|proactive-study|proactive-check|proactive-report|ceilings-check|ceilings-study|ceilings-solve|ceilings-report|rolling-check|rolling-focus|rolling-routes|rolling-study|rolling-report|rolling-weak|loss-check|loss-focus|loss-routes|loss-study|loss-report|loss-radio|confidence-check|confidence-focus|confidence-routes|confidence-study|confidence-report|confidence-regression|rate-check|rate-focus|rate-routes|rate-study|rate-report|age-check|age-prior|age-focus|age-routes|age-study|age-report|due-check|due-focus|due-routes|due-study|due-report|due-prior|coverage-check|coverage-focus|coverage-routes|coverage-study|coverage-report|urgent-check|urgent-focus|urgent-routes|urgent-study|urgent-report|recovery-check|recovery-focus|recovery-routes|recovery-study|recovery-report|limits-check|limits-focus|limits-routes|limits-report|limits-study|timely-inputs|timely-focus|timely-routes|timely-study|timely-check|timely-replay|timely-report|refill-check|refill-diagnose|refill-focus|refill-routes|refill-study|refill-report|net-diagnose|net-check|net-focus|net-trace|net-routes|net-study|net-report|stream-service|stream-bound|stream-bound-check|blockage|blockage-check|gui [1-6]}" >&2; exit 2 ;;
esac
