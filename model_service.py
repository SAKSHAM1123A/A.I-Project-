from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor


class SmartTrafficService:
    CACHE_VERSION = 1

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = Path(base_dir)
        self.cache_path = self.base_dir / "smart_traffic_cache.pkl"
        self._load_and_train()

    @staticmethod
    def _find_col(dataframe: pd.DataFrame, target: str) -> str | None:
        for column in dataframe.columns:
            if target.lower() in column.lower().strip():
                return column
        return None

    @staticmethod
    def _to_binary(series: pd.Series) -> pd.Series:
        normalized = series.astype(str).str.strip().str.lower()
        mapped = normalized.map(
            {
                "true": 1,
                "false": 0,
                "yes": 1,
                "no": 0,
                "1": 1,
                "0": 0,
            }
        )
        numeric = pd.to_numeric(series, errors="coerce")
        return mapped.fillna(numeric).fillna(0).astype(int)

    @staticmethod
    def _fill_missing_numeric(dataframe: pd.DataFrame, columns: list[str]) -> None:
        for column in columns:
            if column not in dataframe.columns:
                dataframe[column] = 0
            dataframe[column] = pd.to_numeric(dataframe[column], errors="coerce")
            median = dataframe[column].median()
            dataframe[column] = dataframe[column].fillna(0 if pd.isna(median) else median)

    @staticmethod
    def _require_choice(choice: str, options: list[str], field_name: str) -> str:
        if choice not in options:
            raise ValueError(f"Unknown {field_name}: {choice}")
        return choice

    @staticmethod
    def _require_int(payload: dict[str, Any], field_name: str, default: int) -> int:
        try:
            return int(payload.get(field_name, default))
        except (TypeError, ValueError) as error:
            raise ValueError(f"Invalid value for {field_name}") from error

    @staticmethod
    def _require_float(payload: dict[str, Any], field_name: str, default: float) -> float:
        try:
            return float(payload.get(field_name, default))
        except (TypeError, ValueError) as error:
            raise ValueError(f"Invalid value for {field_name}") from error

    def _load_and_train(self) -> None:
        traffic_path = self.base_dir / "traffic_enhanced.csv"
        bus_path = self.base_dir / "bus_data_with_date_time.csv"
        metro_path = self.base_dir / "delhi_metro.csv"
        manifest = self._build_manifest(traffic_path, bus_path, metro_path)

        if self._load_from_cache(manifest):
            return

        self.df_traffic = pd.read_csv(traffic_path)
        self.df_bus = pd.read_csv(bus_path)
        self.df_metro = pd.read_csv(metro_path)

        for dataframe in (self.df_traffic, self.df_bus, self.df_metro):
            dataframe.columns = dataframe.columns.str.strip()

        self._prepare_traffic_model()
        self._prepare_bus_model()
        self._prepare_metro_model()
        self._build_metadata()
        self._write_cache(manifest)

    def _build_manifest(self, *paths: Path) -> dict[str, Any]:
        return {
            "version": self.CACHE_VERSION,
            "sources": {
                path.name: {
                    "size": path.stat().st_size,
                    "modified_ns": path.stat().st_mtime_ns,
                }
                for path in paths
            },
        }

    def _cache_payload(self) -> dict[str, Any]:
        return {
            "traffic_model": self.traffic_model,
            "bus_model": self.bus_model,
            "metro_model": self.metro_model,
            "traffic_features": self.traffic_features,
            "bus_features": self.bus_features,
            "metro_features": self.metro_features,
            "road_options": self.road_options,
            "bus_routes": self.bus_routes,
            "ticket_options": self.ticket_options,
            "traffic_defaults": self.traffic_defaults,
            "bus_defaults": self.bus_defaults,
            "metro_defaults": self.metro_defaults,
            "metadata_payload": self.metadata_payload,
        }

    def _load_from_cache(self, manifest: dict[str, Any]) -> bool:
        if not self.cache_path.exists():
            return False

        try:
            with self.cache_path.open("rb") as cache_file:
                cached = pickle.load(cache_file)
        except Exception:
            return False

        if cached.get("manifest") != manifest:
            return False

        payload = cached.get("payload", {})
        for key, value in payload.items():
            setattr(self, key, value)
        return True

    def _write_cache(self, manifest: dict[str, Any]) -> None:
        try:
            with self.cache_path.open("wb") as cache_file:
                pickle.dump({"manifest": manifest, "payload": self._cache_payload()}, cache_file, protocol=pickle.HIGHEST_PROTOCOL)
        except Exception:
            return

    def _prepare_traffic_model(self) -> None:
        dataframe = self.df_traffic.copy()
        dataframe["datetime"] = pd.to_datetime(dataframe["datetime"], errors="coerce")
        dataframe["hour"] = dataframe["datetime"].dt.hour
        dataframe["weekday"] = dataframe["datetime"].dt.weekday
        dataframe["month"] = dataframe["datetime"].dt.month

        for column in ("is_raining", "is_holiday", "is_event"):
            if column in dataframe.columns:
                dataframe[column] = self._to_binary(dataframe[column])
            else:
                dataframe[column] = 0

        self._fill_missing_numeric(
            dataframe,
            ["hour", "weekday", "month", "temperature", "is_raining", "is_holiday", "is_event", "traffic_volume"],
        )

        dataframe["road_type"] = dataframe["road_type"].astype(str).str.strip().replace({"": "Unknown"})
        dataframe_ml = pd.get_dummies(dataframe, columns=["road_type"], prefix="road_type")

        self.traffic_features = [
            "hour",
            "weekday",
            "month",
            "temperature",
            "is_raining",
            "is_holiday",
            "is_event",
            *[column for column in dataframe_ml.columns if column.startswith("road_type_")],
        ]
        self.road_options = sorted(
            column.replace("road_type_", "", 1)
            for column in dataframe_ml.columns
            if column.startswith("road_type_")
        )
        self.traffic_model = RandomForestRegressor(n_estimators=30, random_state=42)
        self.traffic_model.fit(dataframe_ml[self.traffic_features], dataframe_ml["traffic_volume"])

        self.traffic_defaults = {
            "hour": int(round(float(dataframe["hour"].median()))),
            "weekday": int(round(float(dataframe["weekday"].median()))),
            "month": int(round(float(dataframe["month"].median()))),
            "temperature": round(float(dataframe["temperature"].median()), 1),
            "is_raining": int(round(float(dataframe["is_raining"].median()))),
            "is_event": int(round(float(dataframe["is_event"].median()))),
            "road_type": self.road_options[0],
        }

    def _prepare_bus_model(self) -> None:
        dataframe = self.df_bus.copy()

        route_feature_columns = sorted(column for column in dataframe.columns if column.startswith("route_id_"))
        weather_feature_columns = sorted(column for column in dataframe.columns if column.startswith("weather_"))
        route_column = next(
            (column for column in dataframe.columns if "route" in column.lower() and column not in route_feature_columns),
            None,
        )
        weather_column = next(
            (column for column in dataframe.columns if "weather" in column.lower() and column not in weather_feature_columns),
            None,
        )

        if "datetime" in dataframe.columns:
            dataframe["datetime"] = pd.to_datetime(dataframe["datetime"], errors="coerce")
        else:
            dataframe["datetime"] = pd.to_datetime(
                dataframe["date"].astype(str) + " " + dataframe["time"].astype(str),
                errors="coerce",
                dayfirst=True,
            )

        dataframe["hour"] = dataframe["datetime"].dt.hour
        dataframe["weekday"] = dataframe["datetime"].dt.weekday
        dataframe["month"] = dataframe["datetime"].dt.month

        if "is_raining" in dataframe.columns:
            dataframe["is_raining"] = self._to_binary(dataframe["is_raining"])
        elif weather_column:
            dataframe["is_raining"] = dataframe[weather_column].astype(str).str.lower().str.contains("rain").astype(int)
        elif weather_feature_columns:
            rainy_columns = [column for column in weather_feature_columns if "rain" in column.lower()]
            if rainy_columns:
                dataframe["is_raining"] = dataframe[rainy_columns].apply(self._to_binary).any(axis=1).astype(int)
            else:
                dataframe["is_raining"] = 0
        else:
            dataframe["is_raining"] = 0

        for column in route_feature_columns + weather_feature_columns:
            dataframe[column] = self._to_binary(dataframe[column])

        self._fill_missing_numeric(
            dataframe,
            ["hour", "weekday", "month", "is_raining", "capacity", "vehicles", "passengers"],
        )

        if route_feature_columns:
            dataframe_ml = dataframe.copy()
            self.bus_routes = [column.replace("route_id_", "", 1) for column in route_feature_columns]
        else:
            if route_column is None:
                raise ValueError("Bus data must include either a route column or route_id_* encoded columns.")
            dataframe[route_column] = dataframe[route_column].astype(str).str.strip()
            self.bus_routes = sorted(dataframe[route_column].dropna().unique().tolist())
            dataframe_ml = pd.get_dummies(dataframe, columns=[route_column], prefix="route_id")

        self.bus_features = [
            "hour",
            "weekday",
            "month",
            "is_raining",
            "capacity",
            "vehicles",
            *[column for column in dataframe_ml.columns if column.startswith("route_id_")],
        ]
        self.bus_model = RandomForestRegressor(n_estimators=30, random_state=42)
        self.bus_model.fit(dataframe_ml[self.bus_features], dataframe_ml["passengers"])

        self.bus_defaults = {
            "hour": int(round(float(dataframe["hour"].median()))),
            "weekday": int(round(float(dataframe["weekday"].median()))),
            "month": int(round(float(dataframe["month"].median()))),
            "is_raining": int(round(float(dataframe["is_raining"].median()))),
            "capacity": int(round(float(dataframe["capacity"].median()))),
            "vehicles": int(round(float(dataframe["vehicles"].median()))),
            "route": self.bus_routes[0],
        }

    def _prepare_metro_model(self) -> None:
        dataframe = self.df_metro.copy()
        ticket_column = self._find_col(dataframe, "ticket") or "Ticket_Type"
        dataframe[ticket_column] = (
            dataframe[ticket_column]
            .astype(str)
            .str.strip()
            .replace({"": np.nan, "nan": np.nan, "None": np.nan})
            .fillna("Smart Card")
        )
        dataframe["Date"] = pd.to_datetime(dataframe["Date"], errors="coerce")
        dataframe["weekday"] = dataframe["Date"].dt.weekday
        dataframe["month"] = dataframe["Date"].dt.month

        self._fill_missing_numeric(dataframe, ["weekday", "month", "Distance_km", "Fare", "Passengers"])

        dataframe_ml = pd.get_dummies(dataframe, columns=[ticket_column], prefix="ticket")
        self.metro_features = [
            "weekday",
            "month",
            "Distance_km",
            "Fare",
            *[column for column in dataframe_ml.columns if column.startswith("ticket_")],
        ]
        self.ticket_options = sorted(
            column.replace("ticket_", "", 1)
            for column in dataframe_ml.columns
            if column.startswith("ticket_")
        )
        self.metro_model = RandomForestRegressor(n_estimators=30, random_state=42)
        self.metro_model.fit(dataframe_ml[self.metro_features], dataframe_ml["Passengers"])

        self.metro_defaults = {
            "weekday": int(round(float(dataframe["weekday"].median()))),
            "month": int(round(float(dataframe["month"].median()))),
            "distance_km": round(float(dataframe["Distance_km"].median()), 1),
            "fare": round(float(dataframe["Fare"].median()), 2),
            "ticket_type": "Smart Card" if "Smart Card" in self.ticket_options else self.ticket_options[0],
        }

    def _build_metadata(self) -> None:
        self.metadata_payload = {
            "roads": self.road_options,
            "routes": self.bus_routes,
            "ticket_types": self.ticket_options,
            "defaults": {
                "traffic": self.traffic_defaults,
                "bus": self.bus_defaults,
                "metro": self.metro_defaults,
            },
            "weekday_labels": [
                "Monday",
                "Tuesday",
                "Wednesday",
                "Thursday",
                "Friday",
                "Saturday",
                "Sunday",
            ],
            "month_labels": [
                "January",
                "February",
                "March",
                "April",
                "May",
                "June",
                "July",
                "August",
                "September",
                "October",
                "November",
                "December",
            ],
        }

    def metadata(self) -> dict[str, Any]:
        return self.metadata_payload

    def predict_traffic(self, payload: dict[str, Any]) -> dict[str, Any]:
        road_type = self._require_choice(
            str(payload.get("road_type", self.traffic_defaults["road_type"])),
            self.road_options,
            "road type",
        )
        hour = self._require_int(payload, "hour", self.traffic_defaults["hour"])
        weekday = self._require_int(payload, "weekday", self.traffic_defaults["weekday"])
        month = self._require_int(payload, "month", self.traffic_defaults["month"])
        temperature = self._require_float(payload, "temperature", self.traffic_defaults["temperature"])
        is_raining = self._require_int(payload, "is_raining", self.traffic_defaults["is_raining"])
        is_event = self._require_int(payload, "is_event", self.traffic_defaults["is_event"])

        row = pd.DataFrame(0.0, index=[0], columns=self.traffic_features)
        row.loc[0, ["hour", "weekday", "month", "temperature", "is_raining", "is_holiday", "is_event"]] = [
            hour,
            weekday,
            month,
            temperature,
            is_raining,
            0,
            is_event,
        ]
        road_column = f"road_type_{road_type}"
        if road_column in row.columns:
            row.loc[0, road_column] = 1

        prediction = float(self.traffic_model.predict(row[self.traffic_features])[0])
        inputs = {
            "hour": hour,
            "weekday": weekday,
            "month": month,
            "temperature": temperature,
            "is_raining": is_raining,
            "is_event": is_event,
            "road_type": road_type,
        }
        return {
            "mode": "traffic",
            "summary": f"{road_type} road at {hour:02d}:00",
            "prediction": round(prediction, 2),
            "unit": "vehicles/hr",
            "inputs": inputs,
        }

    def predict_bus(self, payload: dict[str, Any]) -> dict[str, Any]:
        route = self._require_choice(
            str(payload.get("route", self.bus_defaults["route"])),
            self.bus_routes,
            "route",
        )
        hour = self._require_int(payload, "hour", self.bus_defaults["hour"])
        weekday = self._require_int(payload, "weekday", self.bus_defaults["weekday"])
        month = self._require_int(payload, "month", self.bus_defaults["month"])
        is_raining = self._require_int(payload, "is_raining", self.bus_defaults["is_raining"])
        capacity = self._require_int(payload, "capacity", self.bus_defaults["capacity"])
        vehicles = self._require_int(payload, "vehicles", self.bus_defaults["vehicles"])

        row = pd.DataFrame(0.0, index=[0], columns=self.bus_features)
        row.loc[0, ["hour", "weekday", "month", "is_raining", "capacity", "vehicles"]] = [
            hour,
            weekday,
            month,
            is_raining,
            capacity,
            vehicles,
        ]
        route_column = f"route_id_{route}"
        if route_column in row.columns:
            row.loc[0, route_column] = 1

        prediction = float(self.bus_model.predict(row[self.bus_features])[0])
        inputs = {
            "hour": hour,
            "weekday": weekday,
            "month": month,
            "is_raining": is_raining,
            "capacity": capacity,
            "vehicles": vehicles,
            "route": route,
        }
        return {
            "mode": "bus",
            "summary": f"Route {route}, {vehicles} vehicles",
            "prediction": round(prediction, 2),
            "unit": "passengers",
            "inputs": inputs,
        }

    def predict_metro(self, payload: dict[str, Any]) -> dict[str, Any]:
        ticket_type = self._require_choice(
            str(payload.get("ticket_type", self.metro_defaults["ticket_type"])),
            self.ticket_options,
            "ticket type",
        )
        weekday = self._require_int(payload, "weekday", self.metro_defaults["weekday"])
        month = self._require_int(payload, "month", self.metro_defaults["month"])
        distance_km = self._require_float(payload, "distance_km", self.metro_defaults["distance_km"])
        fare = self._require_float(payload, "fare", self.metro_defaults["fare"])

        row = pd.DataFrame(0.0, index=[0], columns=self.metro_features)
        row.loc[0, ["weekday", "month", "Distance_km", "Fare"]] = [weekday, month, distance_km, fare]
        ticket_column = f"ticket_{ticket_type}"
        if ticket_column in row.columns:
            row.loc[0, ticket_column] = 1

        prediction = float(self.metro_model.predict(row[self.metro_features])[0])
        inputs = {
            "weekday": weekday,
            "month": month,
            "distance_km": distance_km,
            "fare": fare,
            "ticket_type": ticket_type,
        }
        return {
            "mode": "metro",
            "summary": f"{ticket_type}, {distance_km:.1f} km trip",
            "prediction": round(prediction, 2),
            "unit": "passengers",
            "inputs": inputs,
        }
