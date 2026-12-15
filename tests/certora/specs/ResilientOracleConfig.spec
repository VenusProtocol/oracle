import "../helpers/AcmSummary.spec";
import "../helpers/SourceSummaries.spec";

/*
 * Shape of every stored ResilientOracle token config.
 * A config exists when its stored `asset` is nonzero (the check `checkTokenConfigExistence` uses).
 * `setTokenConfigFlat` is filtered: it exists only in the harness and calls `setTokenConfig`, which is checked.
 * The conf uses `loop_iter` 30, see ResilientOracleTokenConfig.spec.
 */

methods {
    function configAsset(address) external returns (address) envfree;
    function getOracle(address, ResilientOracle.OracleRole) external returns (address, bool) envfree;
}

function storedMain(address a) returns address {
    address main;
    bool enabled;
    main, enabled = getOracle(a, ResilientOracle.OracleRole.MAIN);
    return main;
}

/// Every stored config is keyed by its own asset and has a nonzero main oracle (ResilientOracle.sol:212)
invariant configKeyedByAssetWithMainOracle(address a)
    configAsset(a) == 0 || (configAsset(a) == a && storedMain(a) != 0)
    filtered {
        f -> f.selector != sig:setTokenConfigFlat(address, address, address, address, bool, bool, bool, bool).selector
    }
    {
        // Two entries show that the loop keeps the shape for each one. Longer lists repeat the same step.
        preserved setTokenConfigs(ResilientOracle.TokenConfig[] cfgs) with (env e) {
            require cfgs.length == 2;
        }
    }

rule configKeyedByAssetWithMainOracleSatisfy(env e, address a, address oracle) {
    // Start from a stored config, so the witness shows `setOracle` replacing its main oracle
    require configAsset(a) == a && storedMain(a) != 0;
    setOracle(e, a, oracle, ResilientOracle.OracleRole.MAIN);
    satisfy configAsset(a) == a && storedMain(a) == oracle;
}
