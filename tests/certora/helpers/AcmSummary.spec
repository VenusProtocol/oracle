/*
 * Access Control Manager summary, shared by every spec whose code calls `_checkAccessAllowed`.
 *
 * `isAllowedToCall` answers from `aclAllowedG[caller]`, any value per caller, and ignores the signature string.
 * A role holder is modelled as one caller allowed for every checked function, so access rules prove only that a
 * caller the ACM denies is rejected. The ACM itself is trusted (shared governance assumption).
 * The summary answers even when `accessControlManager` is 0, where the real call reverts on the return decode;
 * `initialize` and `setAccessControlManager` reject a zero ACM, so rules that state exactly when a call reverts
 * require a nonzero ACM. The ACM is taken to be a deployed contract.
 */

methods {
    function _.isAllowedToCall(address caller, string) external => aclAllowedG[caller] expect bool;
}

persistent ghost mapping(address => bool) aclAllowedG;
