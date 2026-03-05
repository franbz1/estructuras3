from __future__ import annotations

import asyncio
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Any

from transaction_engine.engine import TransactionEngine
from transaction_engine.models import FailureRecord, Transaction, TransactionStatus
from transaction_engine.registry import create_default_registry


class TransactionEngineApp:
    def __init__(self) -> None:
        self._engine = TransactionEngine(registry=create_default_registry())
        self._root = tk.Tk()
        self._root.title("Transaction Engine Dashboard")
        self._root.geometry("1250x780")
        self._root.minsize(1100, 700)

        self._amount_var = tk.StringVar(value="10")
        self._source_balance_var = tk.StringVar(value="100")
        self._destination_balance_var = tk.StringVar(value="0")
        self._latency_seconds_var = tk.StringVar(value="0.0")
        self._failure_mode_var = tk.StringVar(value="none")
        self._status_var = tk.StringVar(value="Ready")
        self._processed_total_var = tk.StringVar(value="Processed: 0")
        self._committed_total_var = tk.StringVar(value="Committed: 0")
        self._rolled_back_total_var = tk.StringVar(value="Rolled Back: 0")
        self._failed_count_var = tk.StringVar(value="Failed Buffer Count: 0")

        self._processed_total = 0
        self._committed_total = 0
        self._rolled_back_total = 0
        self._background_events: queue.Queue[dict[str, Any]] = queue.Queue()
        self._active_worker: threading.Thread | None = None

        self._build_layout()
        self._refresh_all_views()
        self._schedule_background_event_polling()

    def run(self) -> None:
        self._root.mainloop()

    def _build_layout(self) -> None:
        container = ttk.Frame(self._root, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        form_frame = ttk.LabelFrame(container, text="Create Transaction")
        form_frame.pack(fill=tk.X, padx=4, pady=4)

        ttk.Label(form_frame, text="Transaction Type").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        transaction_type = ttk.Combobox(form_frame, state="readonly", values=["transaction_type_1"])
        transaction_type.set("transaction_type_1")
        transaction_type.grid(row=0, column=1, sticky="ew", padx=6, pady=4)
        self._transaction_type_input = transaction_type

        ttk.Label(form_frame, text="Amount").grid(row=1, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(form_frame, textvariable=self._amount_var).grid(row=1, column=1, sticky="ew", padx=6, pady=4)

        ttk.Label(form_frame, text="Source Balance").grid(row=2, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(form_frame, textvariable=self._source_balance_var).grid(
            row=2, column=1, sticky="ew", padx=6, pady=4
        )

        ttk.Label(form_frame, text="Destination Balance").grid(row=3, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(form_frame, textvariable=self._destination_balance_var).grid(
            row=3, column=1, sticky="ew", padx=6, pady=4
        )

        ttk.Label(form_frame, text="Latency Seconds").grid(row=4, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(form_frame, textvariable=self._latency_seconds_var).grid(row=4, column=1, sticky="ew", padx=6, pady=4)

        ttk.Label(form_frame, text="Failure Mode").grid(row=5, column=0, sticky="w", padx=6, pady=4)
        failure_mode_input = ttk.Combobox(
            form_frame,
            state="readonly",
            values=["none", "validation_failure", "insufficient_funds"],
            textvariable=self._failure_mode_var,
        )
        failure_mode_input.grid(row=5, column=1, sticky="ew", padx=6, pady=4)

        enqueue_button = ttk.Button(form_frame, text="Enqueue Transaction", command=self._enqueue_transaction)
        enqueue_button.grid(row=6, column=0, sticky="ew", padx=6, pady=(8, 8))
        self._enqueue_button = enqueue_button

        process_next_button = ttk.Button(form_frame, text="Process Next", command=self._process_next_transaction)
        process_next_button.grid(row=6, column=1, sticky="ew", padx=6, pady=(8, 8))
        self._process_next_button = process_next_button

        process_all_button = ttk.Button(form_frame, text="Process All", command=self._process_all_transactions)
        process_all_button.grid(row=7, column=0, sticky="ew", padx=6, pady=(0, 8))
        self._process_all_button = process_all_button

        refresh_button = ttk.Button(
            form_frame,
            text="Refresh Dashboard",
            command=self._refresh_all_views,
        )
        refresh_button.grid(row=7, column=1, sticky="ew", padx=6, pady=(0, 8))
        self._refresh_button = refresh_button

        form_frame.columnconfigure(1, weight=1)

        metrics_frame = ttk.LabelFrame(container, text="Runtime Metrics")
        metrics_frame.pack(fill=tk.X, padx=4, pady=4)
        self._pending_count_label = ttk.Label(metrics_frame, text="Pending: 0")
        self._pending_count_label.pack(side=tk.LEFT, padx=(8, 16), pady=8)
        ttk.Label(metrics_frame, textvariable=self._processed_total_var).pack(side=tk.LEFT, padx=(0, 16))
        ttk.Label(metrics_frame, textvariable=self._committed_total_var).pack(side=tk.LEFT, padx=(0, 16))
        ttk.Label(metrics_frame, textvariable=self._rolled_back_total_var).pack(side=tk.LEFT, padx=(0, 16))
        ttk.Label(metrics_frame, textvariable=self._failed_count_var).pack(side=tk.LEFT, padx=(0, 16))
        ttk.Label(metrics_frame, textvariable=self._status_var).pack(side=tk.LEFT, padx=(0, 8))

        runtime_panes = ttk.Panedwindow(container, orient=tk.VERTICAL)
        runtime_panes.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        top_panel = ttk.Frame(runtime_panes)
        bottom_panel = ttk.Frame(runtime_panes)
        runtime_panes.add(top_panel, weight=3)
        runtime_panes.add(bottom_panel, weight=2)

        top_split = ttk.Panedwindow(top_panel, orient=tk.HORIZONTAL)
        top_split.pack(fill=tk.BOTH, expand=True)

        queue_frame = ttk.LabelFrame(top_split, text="Pending Queue")
        failed_frame = ttk.LabelFrame(top_split, text="Failed Transactions In Memory")
        top_split.add(queue_frame, weight=2)
        top_split.add(failed_frame, weight=3)

        queue_columns = (
            "position",
            "transaction_id",
            "type",
            "amount",
            "source_balance",
            "destination_balance",
            "latency_seconds",
            "is_valid",
            "failure_mode",
        )
        queue_tree = ttk.Treeview(queue_frame, columns=queue_columns, show="headings", height=12)
        queue_tree.heading("position", text="#")
        queue_tree.heading("transaction_id", text="Transaction ID")
        queue_tree.heading("type", text="Type")
        queue_tree.heading("amount", text="Amount")
        queue_tree.heading("source_balance", text="Source")
        queue_tree.heading("destination_balance", text="Destination")
        queue_tree.heading("latency_seconds", text="Latency(s)")
        queue_tree.heading("is_valid", text="Valid")
        queue_tree.heading("failure_mode", text="Failure Mode")
        queue_tree.column("position", width=40, anchor=tk.CENTER, stretch=False)
        queue_tree.column("transaction_id", width=240)
        queue_tree.column("type", width=120)
        queue_tree.column("amount", width=80, anchor=tk.E)
        queue_tree.column("source_balance", width=80, anchor=tk.E)
        queue_tree.column("destination_balance", width=90, anchor=tk.E)
        queue_tree.column("latency_seconds", width=85, anchor=tk.E)
        queue_tree.column("is_valid", width=70, anchor=tk.CENTER)
        queue_tree.column("failure_mode", width=140)
        queue_tree.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        queue_tree.bind("<<TreeviewSelect>>", self._on_pending_transaction_selected)
        self._pending_transactions_tree = queue_tree

        columns = ("transaction_id", "type", "failed_step", "error", "timestamp", "rollback")
        failed_tree = ttk.Treeview(failed_frame, columns=columns, show="headings", height=14)
        failed_tree.heading("transaction_id", text="Transaction ID")
        failed_tree.heading("type", text="Type")
        failed_tree.heading("failed_step", text="Failed Step")
        failed_tree.heading("error", text="Error")
        failed_tree.heading("timestamp", text="Timestamp")
        failed_tree.heading("rollback", text="Rollback")
        failed_tree.column("transaction_id", width=240)
        failed_tree.column("type", width=140)
        failed_tree.column("failed_step", width=120)
        failed_tree.column("error", width=250)
        failed_tree.column("timestamp", width=170)
        failed_tree.column("rollback", width=90, anchor=tk.CENTER)
        failed_tree.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self._failed_transactions_tree = failed_tree

        details_split = ttk.Panedwindow(bottom_panel, orient=tk.HORIZONTAL)
        details_split.pack(fill=tk.BOTH, expand=True)

        current_details_frame = ttk.LabelFrame(details_split, text="Current Transaction Details")
        last_details_frame = ttk.LabelFrame(details_split, text="Last Transaction Details")
        details_split.add(current_details_frame, weight=1)
        details_split.add(last_details_frame, weight=1)

        self._current_details_text = tk.Text(current_details_frame, height=12, wrap=tk.WORD)
        self._current_details_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self._current_details_text.configure(state=tk.DISABLED)|

        self._last_details_text = tk.Text(last_details_frame, height=12, wrap=tk.WORD)
        self._last_details_text.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self._last_details_text.configure(state=tk.DISABLED)

        self._render_text_block(|
            self._current_details_text,
            ["No transaction is currently being processed."],
        )
        self._render_text_block(
            self._last_details_text,
            ["No processed transactions yet."],
        )

    def _enqueue_transaction(self) -> None:
        try:
            context = self._build_context()
            latency_seconds = self._parse_float(self._latency_seconds_var.get(), "Latency Seconds")
        except ValueError as value_error:
            messagebox.showerror("Invalid Input", str(value_error))
            return

        transaction_type = self._transaction_type_input.get()
        transaction_id = self._engine.submit(
            transaction_type=transaction_type,
            context_data=context,
            latency_seconds=latency_seconds,
        )
        self._status_var.set(f"Queued transaction {transaction_id}")
        self._refresh_all_views()

    def _process_next_transaction(self) -> None:
        if self._is_worker_active():
            return
        self._set_controls_processing_state(is_processing=True)
        self._status_var.set("Processing next transaction...")
        self._active_worker = threading.Thread(target=self._worker_process_next, daemon=True)
        self._active_worker.start()

    def _process_all_transactions(self) -> None:
        if self._is_worker_active():
            return
        self._set_controls_processing_state(is_processing=True)
        self._status_var.set("Processing all pending transactions...")
        self._active_worker = threading.Thread(target=self._worker_process_all, daemon=True)
        self._active_worker.start()

    def _refresh_runtime_metrics(self) -> None:
        pending_count = self._engine.get_pending_transactions_count()
        failed_count = len(self._engine.get_failed_transactions())
        self._pending_count_label.configure(text=f"Pending: {pending_count}")
        self._processed_total_var.set(f"Processed: {self._processed_total}")
        self._committed_total_var.set(f"Committed: {self._committed_total}")
        self._rolled_back_total_var.set(f"Rolled Back: {self._rolled_back_total}")
        self._failed_count_var.set(f"Failed Buffer Count: {failed_count}")

    def _refresh_pending_transactions_view(self) -> None:
        for row_id in self._pending_transactions_tree.get_children():
            self._pending_transactions_tree.delete(row_id)

        pending_transactions = self._engine.get_pending_transactions()
        for index, transaction in enumerate(pending_transactions, start=1):
            context_data = transaction.context.values
            self._pending_transactions_tree.insert(
                "",
                tk.END,
                values=(
                    index,
                    str(transaction.transaction_id),
                    transaction.transaction_type,
                    context_data.get("amount"),
                    context_data.get("source_balance"),
                    context_data.get("destination_balance"),
                    transaction.latency_seconds,
                    "yes" if context_data.get("is_valid", True) else "no",
                    context_data.get("requested_failure_mode", "none"),
                ),
            )

    def _refresh_failed_transactions_view(self) -> None:
        for row_id in self._failed_transactions_tree.get_children():
            self._failed_transactions_tree.delete(row_id)

        failure_records = self._engine.get_failed_transactions()
        for record in failure_records:
            self._failed_transactions_tree.insert("", tk.END, values=self._format_failure_record(record))

    def _refresh_all_views(self) -> None:
        self._refresh_runtime_metrics()
        self._refresh_pending_transactions_view()
        self._refresh_failed_transactions_view()

    def _schedule_background_event_polling(self) -> None:
        self._root.after(100, self._poll_background_events)

    def _poll_background_events(self) -> None:
        while True:
            try:
                event = self._background_events.get_nowait()
            except queue.Empty:
                break
            self._handle_background_event(event)

        self._schedule_background_event_polling()

    def _handle_background_event(self, event: dict[str, Any]) -> None:
        event_type = event.get("type")
        if event_type == "transaction_processed":
            transaction: Transaction = event["transaction"]
            self._update_counters(transaction)
            self._status_var.set(f"Processed {transaction.transaction_id} -> {transaction.status.value}")
            self._render_last_transaction_details(transaction)
            self._refresh_all_views()
            return

        if event_type == "transaction_started":
            transaction: Transaction = event["transaction"]
            self._status_var.set(f"Processing {transaction.transaction_id}...")
            self._render_current_processing_transaction_details(transaction)
            self._refresh_all_views()
            return

        if event_type == "empty_queue":
            self._status_var.set("No pending transactions")
            self._render_no_current_processing_details()
            self._refresh_all_views()
            return

        if event_type == "batch_progress":
            processed_count = event["processed_count"]
            self._status_var.set(f"Processing all... completed {processed_count}")
            self._refresh_all_views()
            return

        if event_type == "processing_finished":
            processed_count = event.get("processed_count", 0)
            if processed_count > 0:
                self._status_var.set(f"Finished processing {processed_count} transaction(s)")
            else:
                self._status_var.set("No pending transactions")
            self._render_no_current_processing_details()
            self._set_controls_processing_state(is_processing=False)
            self._active_worker = None
            self._refresh_all_views()
            return

        if event_type == "processing_error":
            error_message = event.get("error", "Unknown processing error")
            self._status_var.set("Processing failed")
            self._set_controls_processing_state(is_processing=False)
            self._active_worker = None
            messagebox.showerror("Processing Error", error_message)
            self._refresh_all_views()

    def _worker_process_next(self) -> None:
        try:
            transaction = asyncio.run(self._engine.process_next_async(on_transaction_started=self._on_transaction_started))
            if transaction is None:
                self._background_events.put({"type": "empty_queue"})
                self._background_events.put({"type": "processing_finished", "processed_count": 0})
                return

            self._background_events.put({"type": "transaction_processed", "transaction": transaction})
            self._background_events.put({"type": "processing_finished", "processed_count": 1})
        except Exception as processing_error:  # pragma: no cover
            self._background_events.put({"type": "processing_error", "error": str(processing_error)})

    def _worker_process_all(self) -> None:
        processed_count = 0
        try:
            while True:
                transaction = asyncio.run(
                    self._engine.process_next_async(on_transaction_started=self._on_transaction_started)
                )
                if transaction is None:
                    break
                processed_count += 1
                self._background_events.put({"type": "transaction_processed", "transaction": transaction})
                self._background_events.put({"type": "batch_progress", "processed_count": processed_count})

            if processed_count == 0:
                self._background_events.put({"type": "empty_queue"})
            self._background_events.put({"type": "processing_finished", "processed_count": processed_count})
        except Exception as processing_error:  # pragma: no cover
            self._background_events.put({"type": "processing_error", "error": str(processing_error)})

    def _is_worker_active(self) -> bool:
        return self._active_worker is not None and self._active_worker.is_alive()

    def _set_controls_processing_state(self, is_processing: bool) -> None:
        state = tk.DISABLED if is_processing else tk.NORMAL
        self._enqueue_button.configure(state=state)
        self._process_next_button.configure(state=state)
        self._process_all_button.configure(state=state)
        self._refresh_button.configure(state=tk.NORMAL)

    def _on_pending_transaction_selected(self, _: tk.Event[tk.Misc]) -> None:
        if self._is_worker_active():
            return
        selected_rows = self._pending_transactions_tree.selection()
        if not selected_rows:
            return

        selected_values = self._pending_transactions_tree.item(selected_rows[0], "values")
        if not selected_values:
            return

        transaction_id = selected_values[1]
        pending_transactions = self._engine.get_pending_transactions()
        for transaction in pending_transactions:
            if str(transaction.transaction_id) == transaction_id:
                self._render_current_transaction_details(transaction)
                return

    def _on_transaction_started(self, transaction: Transaction) -> None:
        self._background_events.put({"type": "transaction_started", "transaction": transaction})

    def _render_current_processing_transaction_details(self, transaction: Transaction) -> None:
        self._render_transaction_details(
            target_text_widget=self._current_details_text,
            transaction=transaction,
            title="Current Processing Transaction",
        )

    def _render_current_transaction_details(self, transaction: Transaction) -> None:
        self._render_transaction_details(
            target_text_widget=self._current_details_text,
            transaction=transaction,
            title="Current Pending Transaction",
        )

    def _render_no_current_processing_details(self) -> None:
        self._render_text_block(
            self._current_details_text,
            ["No transaction is currently being processed."],
        )

    def _render_last_transaction_details(self, transaction: Transaction) -> None:
        self._render_transaction_details(
            target_text_widget=self._last_details_text,
            transaction=transaction,
            title="Last Processed Transaction",
        )

    def _render_transaction_details(
        self,
        target_text_widget: tk.Text,
        transaction: Transaction,
        title: str,
    ) -> None:
        data = transaction.context.values
        lines = [
            title,
            "-" * len(title),
            f"transaction_id: {transaction.transaction_id}",
            f"transaction_type: {transaction.transaction_type}",
            f"status: {transaction.status.value}",
            f"amount: {data.get('amount')}",
            f"source_balance: {data.get('source_balance')}",
            f"destination_balance: {data.get('destination_balance')}",
            f"latency_seconds: {transaction.latency_seconds}",
            f"requested_failure_mode: {data.get('requested_failure_mode', 'none')}",
            f"is_valid: {data.get('is_valid')}",
            f"execution_trace: {data.get('execution_trace', [])}",
            f"rollback_trace: {data.get('rollback_trace', [])}",
        ]
        self._render_text_block(target_text_widget, lines)

    def _render_text_block(self, target_text_widget: tk.Text, lines: list[str]) -> None:
        target_text_widget.configure(state=tk.NORMAL)
        target_text_widget.delete("1.0", tk.END)
        target_text_widget.insert(tk.END, "\n".join(lines))
        target_text_widget.configure(state=tk.DISABLED)

    def _build_context(self) -> dict[str, Any]:
        amount = self._parse_int(self._amount_var.get(), "Amount")
        source_balance = self._parse_int(self._source_balance_var.get(), "Source Balance")
        destination_balance = self._parse_int(self._destination_balance_var.get(), "Destination Balance")
        failure_mode = self._failure_mode_var.get()

        context: dict[str, Any] = {
            "amount": amount,
            "source_balance": source_balance,
            "destination_balance": destination_balance,
            "is_valid": True,
            "requested_failure_mode": failure_mode,
        }

        if failure_mode == "validation_failure":
            context["is_valid"] = False
        elif failure_mode == "insufficient_funds":
            context["source_balance"] = min(source_balance, amount - 1)

        return context

    def _update_counters(self, transaction: Transaction) -> None:
        self._processed_total += 1
        if transaction.status is TransactionStatus.COMMITTED:
            self._committed_total += 1
        elif transaction.status is TransactionStatus.ROLLED_BACK:
            self._rolled_back_total += 1

    def _parse_int(self, raw_value: str, field_name: str) -> int:
        try:
            return int(raw_value)
        except ValueError as value_error:
            raise ValueError(f"{field_name} must be a valid integer") from value_error

    def _parse_float(self, raw_value: str, field_name: str) -> float:
        try:
            parsed_value = float(raw_value)
        except ValueError as value_error:
            raise ValueError(f"{field_name} must be a valid number") from value_error

        if parsed_value < 0:
            raise ValueError(f"{field_name} must be zero or greater")
        return parsed_value

    def _format_failure_record(self, failure_record: FailureRecord) -> tuple[str, str, str, str, str, str]:
        return (
            str(failure_record.transaction_id),
            failure_record.transaction_type,
            failure_record.failed_step_name,
            failure_record.error_message,
            failure_record.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "yes" if failure_record.rollback_executed else "no",
        )


def run_ui() -> None:
    TransactionEngineApp().run()
