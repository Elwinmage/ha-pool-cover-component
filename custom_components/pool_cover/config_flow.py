"""Config and options flow for the pool cover detection."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.helpers import selector

from .const import (
    CONF_CAMERA,
    CONF_CONFIRMATIONS,
    CONF_DAY_INTERVAL,
    CONF_LIGHT,
    CONF_LIGHT_DELAY,
    CONF_NIGHT_INTERVAL,
    CONF_SCORE_HIGH,
    CONF_SCORE_LOW,
    CONF_TOLERANCE,
    DEFAULT_CONFIRMATIONS,
    DEFAULT_DAY_INTERVAL,
    DEFAULT_LIGHT_DELAY,
    DEFAULT_NIGHT_INTERVAL,
    DEFAULT_REJECT_DISTANCE,
    DEFAULT_SCORE_HIGH,
    DEFAULT_SCORE_LOW,
    DOMAIN,
    MAX_REJECT_DISTANCE,
    MIN_REJECT_DISTANCE,
)

CAMERA_SELECTOR = selector.EntitySelector(
    selector.EntitySelectorConfig(domain="camera"),
)
LIGHT_SELECTOR = selector.EntitySelector(
    selector.EntitySelectorConfig(domain=["light", "switch"]),
)


def _interval(minimum: int, maximum: int) -> selector.NumberSelector:
    """Return a minutes selector."""
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=1,
            unit_of_measurement="min",
            mode=selector.NumberSelectorMode.BOX,
        )
    )


class PoolCoverConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the camera to watch."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Create the entry from a camera entity."""
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_CAMERA])
            self._abort_if_unique_id_configured()
            camera_entity = user_input.pop(CONF_CAMERA)
            return self.async_create_entry(
                title=self._title_for(camera_entity),
                data={CONF_CAMERA: camera_entity},
                options=user_input,
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_CAMERA): CAMERA_SELECTOR,
                vol.Optional(CONF_LIGHT): LIGHT_SELECTOR,
                vol.Optional(CONF_DAY_INTERVAL, default=DEFAULT_DAY_INTERVAL): _interval(1, 1440),
                vol.Optional(CONF_NIGHT_INTERVAL, default=DEFAULT_NIGHT_INTERVAL): _interval(
                    1, 1440
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    def _title_for(self, entity_id: str) -> str:
        """Return a readable title for the entry."""
        state = self.hass.states.get(entity_id)
        if state and (name := state.attributes.get("friendly_name")):
            return str(name)
        return entity_id.split(".", 1)[-1].replace("_", " ").title()

    @staticmethod
    def async_get_options_flow(config_entry) -> OptionsFlow:
        """Return the options flow."""
        return PoolCoverOptionsFlow()


class PoolCoverOptionsFlow(OptionsFlow):
    """Tune the thresholds without touching the learned colours."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show and store the tunables."""
        options = self.config_entry.options
        if user_input is not None:
            # The regions and the learned model belong to the card; merging
            # keeps them when only the thresholds are edited here.
            merged = {**options, **user_input}
            if not user_input.get(CONF_LIGHT):
                merged.pop(CONF_LIGHT, None)
            return self.async_create_entry(data=merged)

        def current(key: str, default: Any) -> Any:
            value = options.get(key)
            return default if value is None else value

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_LIGHT, description={"suggested_value": options.get(CONF_LIGHT)}
                ): LIGHT_SELECTOR,
                vol.Optional(
                    CONF_LIGHT_DELAY, default=current(CONF_LIGHT_DELAY, DEFAULT_LIGHT_DELAY)
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, max=30, step=0.5, unit_of_measurement="s")
                ),
                vol.Optional(
                    CONF_DAY_INTERVAL, default=current(CONF_DAY_INTERVAL, DEFAULT_DAY_INTERVAL)
                ): _interval(1, 1440),
                vol.Optional(
                    CONF_NIGHT_INTERVAL,
                    default=current(CONF_NIGHT_INTERVAL, DEFAULT_NIGHT_INTERVAL),
                ): _interval(1, 1440),
                vol.Optional(
                    CONF_TOLERANCE, default=current(CONF_TOLERANCE, DEFAULT_REJECT_DISTANCE)
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=MIN_REJECT_DISTANCE,
                        max=MAX_REJECT_DISTANCE,
                        step=0.005,
                        mode=selector.NumberSelectorMode.SLIDER,
                    )
                ),
                vol.Optional(
                    CONF_SCORE_LOW, default=current(CONF_SCORE_LOW, DEFAULT_SCORE_LOW)
                ): selector.NumberSelector(selector.NumberSelectorConfig(min=0, max=1, step=0.05)),
                vol.Optional(
                    CONF_SCORE_HIGH, default=current(CONF_SCORE_HIGH, DEFAULT_SCORE_HIGH)
                ): selector.NumberSelector(selector.NumberSelectorConfig(min=0, max=1, step=0.05)),
                vol.Optional(
                    CONF_CONFIRMATIONS,
                    default=current(CONF_CONFIRMATIONS, DEFAULT_CONFIRMATIONS),
                ): selector.NumberSelector(selector.NumberSelectorConfig(min=1, max=10, step=1)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
