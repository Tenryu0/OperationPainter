# Operation Painter

**Dynamic Narrative Skin Expansion for ACE COMBAT 8: WINGS OF THEVE**

Operation Painter expands the original Narrative Skin system with additional liveries based on existing in-game assets, while preserving the game's dynamic campaign markings, pilot identities and story progression.

**35 Aircraft · 95 Additional Narrative Skins · 130 Total Options**

## Features

- Full coverage of 35 aircraft.
- Additional narrative liveries based on existing in-game assets.
- Dynamic pilot numbers, squadron markings and campaign progression.
- Preservation of original story-specific and mandatory liveries.
- Independent skin preferences for each aircraft.
- Seamless switching between original and additional narrative skins.
- One unified installation package.

Unlike conventional skin replacements, Operation Painter extends the existing narrative system without replacing the original Narrative Skin.

## Installation

### Requirements

- ACE COMBAT 8 — PC / Steam
- [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS) (Lua 5.4)
- IoStoreLoaderMod 1.3.1

### Standard Installation

1. Close the game and remove any previous version of Operation Painter.
2. Download `OperationPainter_0.9.14_Grouped.zip` from [Release v0.9.14](https://github.com/Tenryu0/OperationPainter/releases/tag/v0.9.14).
3. Extract both included directories into your UE4SS `Mods` folder, preserving the existing loader and its configuration.
4. Enable Operation Painter and launch the game.

The resulting directory structure should be:

```text
Mods/
├── OperationPainter/
└── IoStoreLoaderMod/
    └── OperationPainter/
```

### Portable Launcher Installation

Operation Painter is also compatible with [AC8 Integrated Mod — Community Maintained Edition](https://github.com/Tenryu0/AC8-Integrated-Mod-Fix).

Import the installation package through the Extra Mods manager and enable it before launching the game.

The mouse flight control mod itself is not required.

### Uninstallation

Close the game and remove the two Operation Painter directories shown above, or uninstall the package through the portable launcher. Keep IoStoreLoaderMod itself installed.

## Usage

Select **Narrative Skin** in the campaign aircraft selection menu, then choose your preferred livery from the additional dropdown menu.

- **I** — Original Narrative Skin
- **II–V** — Additional narrative liveries, depending on the aircraft

Your selection is saved independently for each aircraft. On Su-30SM -MHY- and ADFX-02 -PIX-, III is now Special Skin and IV is I3. The saved preference tracks the slot, so choose IV once to keep the old I3 appearance.

Regular skins remain accessible through the original skin selection menu.

## Compatibility

Designed for offline single-player campaigns.

Original story restrictions and protected character-specific liveries remain intact. Markings baked directly into the original base textures may differ when using alternative liveries.

Game updates may affect compatibility. Mods that modify the same narrative material references may conflict.

See [Known Issues](KNOWN_ISSUES.md) for details.

## For Developers

Operation Painter uses prebuilt Material Instance Constant (MIC) variants and controlled runtime material routing to extend the native narrative skin system.

The repository includes the runtime source code, automated production pipeline, resource analysis tools, aircraft configurations, material generation tools and regression tests.

The original game remains responsible for pilot identities, narrative stages and material loading.

Contributions, technical improvements and further research are welcome, subject to the project's licensing terms.

| Documentation | Description |
|---|---|
| [Development Overview](DEVELOPMENT_OVERVIEW.md) | Technical research and development overview |
| [Architecture](ARCHITECTURE.md) | Runtime routing and material architecture |
| [Build Guide](BUILD_GUIDE.md) | Development environment and production pipeline |
| [Aircraft Catalog](AIRCRAFT_CATALOG.md) | Aircraft and livery configurations |
| [Changelog](CHANGELOG.md) | Development history |
| [Known Issues](KNOWN_ISSUES.md) | Compatibility and limitations |
| [Third-Party Notices](THIRD_PARTY_NOTICES.md) | Dependencies and acknowledgements |

## Project Status

All 35 aircraft passed in-game acceptance testing in version 0.9.12 on Steam Build 26581806.

The maintainer confirmed the v0.9.14 package in-game on Steam Build 27079173. This update changes the Su-30SM -MHY- and ADFX-02 -PIX- livery options; the other 33 aircraft and shared runtime are unchanged. See the [release notes](docs/RELEASE-v0.9.14.md). The installation ZIP is distributed as a release asset, not stored in the source repository.

## Credits

- **Tenryu0** — Project design, development, livery selection and in-game testing.
- **OpenAI Codex** — AI-assisted development, technical research and automated production.
- **UE4SS, IoStoreLoaderMod and ACE8 Skin Studio contributors** — Tools and infrastructure supporting the project.

## Disclaimer

Operation Painter is an unofficial community project and is not affiliated with Bandai Namco Entertainment or Project Aces.

Original game assets and trademarks belong to their respective owners.

Project licensing is pending.
